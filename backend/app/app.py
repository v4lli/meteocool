import eventlet
eventlet.monkey_patch()

import datetime
import json
import logging
import time
import getopt

hooksEnabled = None
try:
    import hooks
    hooksEnabled = True
except ImportError:
    hooksEnabled = False

from pymongo import MongoClient
from flask import Flask, request, jsonify
from flask_socketio import SocketIO
import geopy.distance

logging.basicConfig(level=logging.WARN, format='%(asctime)s %(levelname)s %(message)s')

db_client = MongoClient("mongodb://mongo:27017/")
# both will be created automatically when the first document is inserted
db = db_client["meteocool"]
collection = db["collection"]
pressure = db["pressure"]

app = Flask(__name__)
socketio = SocketIO(app, async_mode='eventlet', cookie=None, message_queue="amqp://mq")

# Background thread started by the internal API endpoint, triggered
# by the dwd backend container. newTileJson needs to be a valid
# tileJSON structure.
def update_all_clients(newTileJson):
    socketio.emit("map_update", newTileJson, namespace="/tile")

# Internal API endpoint, triggered by the dwd backend container.
@app.route("/internal/publish_new_tileset", methods=["POST"])
def publish_tileset():
    data = request.get_json()
    if data:
        socketio.start_background_task(update_all_clients, data)
        return "OK"
    else:
        return "ERROR"

# Public API endpoint, used by the iOS app to notify the backend about an
# acknowledged notification.
@app.route("/clear_notification", methods=["POST"])
def clear_notification():
    data = request.get_json()
    token = None
    if data:
        try:
            token = data["token"]
        except KeyError:
            logging.warning("clear_notification missing_keys")
            return jsonify(success=False, message="bad request, missing keys")
        if not isinstance(token, str) or len(token) > 256 or len(token) < 32:
            logging.warning("clear_notification invalid_token")
            return jsonify(success=False, message="bad token")

        obj = db.collection.find_one({"token": str(token)})
        if not obj or not "_id" in obj:
            logging.warning("clear_notification unknown_device")
            return jsonify(success=False)
        db.collection.update_one({"_id": obj["_id"]}, {"$set": {"ios_onscreen": False}})
        if hooksEnabled:
            try:
                hooks.post_clear(token, data["from"])
            except Exception:
                logging.error("clear_notification hook_failed")
                return jsonify(success=False), 500
    return jsonify(success=True)


# Public API endpoint, used by mobile devies to
# register notification requests for incoming rain. Expects a
# JSON dict containing the following keys:
#  - lat: float
#  - lon: float
#  - ahead: int - look n minutes into the future (5 minute steps, max=60)
#  - source: string - "ios" or "android"
#  - token: string - for source=ios, a valid APNS push token, for android
#           a valid android token
@app.route("/post_location", methods=["POST"])
def post_location():
    return save_location_to_backend(request.get_json())

def save_location_to_backend(data):
    if not data:
        return jsonify(success=False, message="bad request")
    try:
        if data["lang"] == "de":
            lang = "de"
        else:
            lang = "en"
    except KeyError:
        lang = "en"

    try:
        lat = data["lat"]
        lon = data["lon"]
        source = data["source"]
        ahead = data["ahead"]
        intensity = data["intensity"]
        token = data["token"]
        accuracy = data["accuracy"]
    except KeyError:
        logging.warning("post_location missing_keys")
        return jsonify(success=False, message="bad request, missing keys")
    else:
        if not isinstance(lat, float) or not isinstance(lon, float):
            logging.warning("post_location invalid_coordinates")
            return jsonify(success=False, message="bad lat/lon")
        if not isinstance(accuracy, float) and not isinstance(accuracy, int):
            logging.warning("post_location invalid_accuracy")
            return jsonify(success=False, message="invalid accuracy")
        if source != "ios" and source != "android":
            logging.warning("post_location invalid_source")
            return jsonify(success=False, message="bad source")
        if not isinstance(token, str) or len(token) > 192 or len(token) < 32:
            if token != "anon" and token != "anon2":
                logging.warning("post_location invalid_token")
                return jsonify(success=False, message="bad token")
        if not isinstance(ahead, int) or ahead < 0 or ahead > 60:
            logging.warning("post_location invalid_ahead")
            return jsonify(success=False, message="invalid ahead value")
        if not isinstance(intensity, int) or intensity < 0 or intensity > 130:
            logging.warning("post_location invalid_intensity")
            return jsonify(success=False, message="invalid intensity value")

        ## TRAVEL MODE
        # get current speed as reported by the device
        try:
            speed = data["speed"]
        except KeyError:
            speed = 0
        if not isinstance(speed, float) and not isinstance(speed, int):
            logging.warning("post_location invalid_speed")
            return jsonify(success=False, message="invalid speed value")
        # get last speed and last updated time
        obj = db.collection.find_one({"token": str(token)})
        last_speed = -1
        last_time = datetime.datetime.utcnow()
        last_time = None
        last_latlon = None
        if obj and "_id" in obj:
            try:
                last_speed = obj["travelmode_speed"]
                last_time = obj["last_updated"]
                last_latlon = (obj["lat"], obj["lon"])
            except KeyError:
                last_speed = -1
                pass

        def calculate_travelspeed(last_time, last_latlon, current_speed, current_latlon):
            # If the client reports a value and we have none, takt the one from
            # the client.
            ret_speed = 0
            if not current_latlon or not last_latlon:
                if current_speed >= 0:
                    ret_speed = current_speed
            else:
                if last_latlon:
                    # based on the last update and the last update's timestamp,
                    # we can calculate an average speed between the old location
                    # and the new one.
                    km_dist = geopy.distance.vincenty((last_latlon[0], last_latlon[1]), (current_latlon[0], current_latlon[1])).km
                    h_diff = (datetime.datetime.utcnow()-last_time).total_seconds()/3600
                    ret_speed = km_dist/h_diff
                else:
                    # well we're fucked now
                    pass

            # XXX accuracy is totally ignored still
            return ret_speed, -1

        travelmode_speed, travelmode_accuracy = calculate_travelspeed(last_time, last_latlon, speed, (lat, lon))

        # XXX this will override ios_onscreen! FIXME ... or not?
        insert_data = {
            "lat": lat,
            "lon": lon,
            "accuracy": accuracy,
            "intensity": intensity,
            "ahead": ahead,
            "lang": lang,
            "last_updated": datetime.datetime.utcnow(),
            "last_push": datetime.datetime.utcfromtimestamp(0),
            "ios_onscreen": False,
            "travelmode_speed": travelmode_speed,
            "travelmode_accuracy": travelmode_accuracy,
            "source": source,
            "token": token
        }
        key = {"token": token}

        if token != "anon" and not "ignore" in data:
            db.collection.update(key, insert_data, upsert=True)

    try:
        altitude = data["altitude"]
        verticalAccuracy = data["verticalAccuracy"]
        pressure = data["pressure"]
        timestamp = data["timestamp"]
        # lat + lon + accuracy already processed above
    except KeyError:
        pass
    else:
        invalidKey = None
        if not isinstance(altitude, float) and not isinstance(altitude, int):
            invalidKey = "altitude"
        if not isinstance(verticalAccuracy, int) and not isinstance(verticalAccuracy, float):
            invalidKey = "verticalAccuracy"
        if not isinstance(pressure, float) and not isinstance(pressure, int):
            invalidKey = "pressure"
        if not isinstance(timestamp, float):
            if isinstance(timestamp, int):
                timestamp = float(timestamp)
            else:
                invalidKey = "timestamp"

        if invalidKey:
            logging.warning("post_location invalid_%s", invalidKey)
            return jsonify(success=False, message="invalid non-omitted value %s" % invalidKey)

        device_str = source
        if "device" in data:
            if isinstance(data["device"], str) and len(data["device"]) < 128 and len(data["device"]) > 0:
                device_str = data["device"]

        pressure_data = {
            "lat": lat,
            "lon": lon,
            "altitude": altitude,
            "verticalAccuracy": float(verticalAccuracy),
            "pressure": pressure,
            "receivedTimestamp": datetime.datetime.utcnow(),
            "device": device_str,
            "deviceTimestamp": timestamp
        }
        if not "ignore" in data:
            db.pressure.insert(pressure_data)

    if hooksEnabled:
        try:
            hooks.post_insert(data, travelmode_speed)
        except Exception:
            logging.error("post_location hook_failed")

    return jsonify(success=True)

@app.route("/unregister", methods=["POST"])
def unregister():
    if not data:
        return jsonify(success=False, message="bad request")
    try:
        token = data["token"]
    except KeyError:
        return jsonify(success=False, message="bad request")

    if not isinstance(token, str) or len(token) > 192 or len(token) < 32:
        logging.warning("unregister invalid_token")
        return jsonify(success=False, message="bad token")

    obj = db.collection.find_one({"token": str(token)})
    if not obj or not "_id" in obj:
        logging.warning("unregister unknown_device")
        return jsonify(success=False)
    db.collection.remove(obj["_id"])

# Executed when a new websocket client connects. Currently no-op.
@socketio.on("connect", namespace="/tile")
def log_connection():
    logging.warn("client connected")

if __name__ == "__main__":
    logging.warn("Starting meteocool backend app.py...")
    socketio.run(app, host="0.0.0.0")

# vim: set ts=4 sw=4 expandtab:
