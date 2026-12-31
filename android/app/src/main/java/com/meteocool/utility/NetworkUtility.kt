package com.meteocool.utility

import android.util.Log
import com.google.gson.Gson
import java.net.HttpURLConnection
import java.net.URL

class NetworkUtility {
    companion object {
        val POST_CLIENT_DATA = URL("https://meteocool.com/post_location")
        val POST_CLEAR_NOTIFICATION = URL("https://meteocool.com/clear_notification")
        val POST_UNREGISTER_TOKEN = URL("https://meteocool.com/unregister")

        fun sendPostRequest(json: JSON, url: URL) {
            val body = Gson().toJson(json)
            try {
                val connection = url.openConnection() as HttpURLConnection
                try {
                    connection.requestMethod = "POST"
                    connection.doOutput = true
                    connection.setRequestProperty("Content-Type", "application/json")
                    connection.outputStream.bufferedWriter().use { it.write(body) }
                    val status = connection.responseCode
                    Log.d("NetworkUtility", "HTTP-Response $status")
                } finally {
                    connection.disconnect()
                }
            } catch (_: Exception) {
                Log.d("NetworkUtility", "Upload Error")
            }
        }
    }
}
