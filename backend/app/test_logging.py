import app
from unittest import TestCase
from unittest.mock import patch


class RequestLoggingTest(TestCase):
    @patch.object(app, "hooksEnabled", True)
    @patch.object(app, "hooks", create=True)
    @patch.object(app, "db")
    def test_device_data_stays_out_of_logs(self, db, hooks):
        client = app.app.test_client()
        data = dict(token="test-device-" * 4, lat=42.456789, lon=6.112233,
                    source="ios", accuracy=2, intensity=20, ahead=10,
                    pressure=929.8, timestamp=9876.5, verticalAccuracy=3, altitude=240)
        db.collection.find_one.return_value = None
        hooks.post_insert.side_effect = RuntimeError(data["token"])

        with self.assertLogs(level="DEBUG") as logs:
            self.assertTrue(client.post("/post_location", json=data).get_json()["success"])
            invalid = dict(data, pressure="invalid")
            self.assertFalse(client.post("/post_location", json=invalid).get_json()["success"])
            db.collection.find_one.return_value = {"_id": 1}
            ack = {"token": data["token"], "from": "foreground"}
            self.assertTrue(client.post("/clear_notification", json=ack).get_json()["success"])
            hooks.post_clear.side_effect = RuntimeError(data["token"])
            self.assertEqual(client.post("/clear_notification", json=ack).status_code, 500)

        for field in ("token", "lat", "lon", "pressure", "timestamp"):
            self.assertNotIn(str(data[field]), "\n".join(logs.output))
