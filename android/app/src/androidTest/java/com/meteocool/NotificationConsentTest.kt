package com.meteocool

import android.content.ContextWrapper
import android.content.pm.PackageManager
import android.preference.PreferenceManager
import androidx.test.platform.app.InstrumentationRegistry
import com.meteocool.security.Validator
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NotificationConsentTest {
    @Test
    fun locationUploadsRequireOptInAndLocationPermission() {
        val context = object : ContextWrapper(InstrumentationRegistry.getInstrumentation().context) {
            var grant = PackageManager.PERMISSION_GRANTED
            override fun checkPermission(permission: String, pid: Int, uid: Int) = grant
        }
        val preferences = PreferenceManager.getDefaultSharedPreferences(context)
        preferences.edit().remove("notification").apply()
        assertFalse(Validator.canUploadLocation(context))
        preferences.edit().putBoolean("notification", true).apply()
        assertTrue(Validator.canUploadLocation(context))
        context.grant = PackageManager.PERMISSION_DENIED
        assertFalse(Validator.canUploadLocation(context))
        preferences.edit().putBoolean("notification", false).apply()
        context.grant = PackageManager.PERMISSION_GRANTED
        assertFalse(Validator.canUploadLocation(context))
    }
}
