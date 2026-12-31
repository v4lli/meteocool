package com.meteocool.location

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.google.android.gms.location.LocationResult
import com.meteocool.security.Validator
import com.meteocool.location.LocationResultHelper.Companion.getDistanceToLastLocation

class LocationUpdatesBroadcastReceiver : BroadcastReceiver(){

    companion object {
        internal const val ACTION_PROCESS_UPDATES = "com.meteocool.backgroundlocationupdates.action" + ".PROCESS_UPDATES"
    }

    override fun onReceive(context: Context, intent: Intent?) {
        if (intent?.action != ACTION_PROCESS_UPDATES || !Validator.canUploadLocation(context)) return
        val location = LocationResult.extractResult(intent)?.lastLocation ?: return
        if (getDistanceToLastLocation(location, context) > 499f) {
            UploadLocation(context.applicationContext).execute(location)
        }
        LocationResultHelper(context, location).saveResults()
    }
}
