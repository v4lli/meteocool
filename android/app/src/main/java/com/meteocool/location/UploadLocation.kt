package com.meteocool.location

import android.content.Context
import android.location.Location
import android.os.AsyncTask
import android.preference.PreferenceManager
import com.meteocool.security.Validator
import com.meteocool.utility.JSONPost
import com.meteocool.utility.NetworkUtility
import java.util.*

class UploadLocation(private val context: Context): AsyncTask<Location, Unit, Unit>() {
    override fun doInBackground(vararg params: Location) {
        if (!Validator.canUploadLocation(context)) return
        val token = PreferenceManager.getDefaultSharedPreferences(context).getString("fb", null) ?: return
        val location = params[0]
        val verticalAccuracy = if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O) {
            location.verticalAccuracyMeters
        } else {
            -1.0f
        }

        NetworkUtility.sendPostRequest(
            JSONPost(
                location.latitude,
                location.longitude,
                location.altitude,
                location.accuracy,
                verticalAccuracy,
                123.0,
                System.currentTimeMillis().toDouble(),
                token,
                "android",
                LocationResultHelper.NOTIFICATION_TIME,
                LocationResultHelper.NOTIFICATION_INTENSITY,
                Locale.getDefault().language
            ), NetworkUtility.POST_CLIENT_DATA
        )
    }
}
