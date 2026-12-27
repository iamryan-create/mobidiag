package io.github.iamryan_create.mobidiag.probe

import android.content.Context
import android.content.pm.PackageManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.wifi.WifiManager
import android.os.Build
import android.telephony.TelephonyManager
import io.github.iamryan_create.mobidiag.Group
import io.github.iamryan_create.mobidiag.attempt
import io.github.iamryan_create.mobidiag.facts

object Connections {
    @Suppress("DEPRECATION")
    fun read(context: Context): List<Group> {
        val wifi = context.applicationContext.getSystemService(WifiManager::class.java)
        val phone = context.getSystemService(TelephonyManager::class.java)
        fun has(name: String) = context.packageManager.hasSystemFeature(name)
        return listOf(
            facts("Wi-Fi") {
                if (Build.VERSION.SDK_INT >= 30) add("Newest generation", generation { wifi.isWifiStandardSupported(it) })
                val bands = buildList {
                    add("2.4")
                    if (wifi.is5GHzBandSupported) add("5")
                    if (Build.VERSION.SDK_INT >= 30 && wifi.is6GHzBandSupported) add("6")
                }
                add("Bands", "${bands.joinToString()} GHz")
                yes("Wi-Fi Direct", has(PackageManager.FEATURE_WIFI_DIRECT))
                yes("Wi-Fi Aware", has(PackageManager.FEATURE_WIFI_AWARE))
                val link = attempt { wifi.connectionInfo }?.takeIf { onWifi(context) }
                add("Speed of this connection", link?.linkSpeed?.takeIf { it > 0 }?.let { "$it Mbit/s" })
                add("Signal", link?.rssi?.takeIf { it > -127 }?.let { "$it dBm, ${signal(it)}" })
                add("Channel", link?.frequency?.takeIf { it > 0 }?.let { "$it MHz" })
            },
            facts("Mobile network") {
                yes("Telephone", has(PackageManager.FEATURE_TELEPHONY))
                if (Build.VERSION.SDK_INT >= 30) add("SIM cards at once", attempt { phone.activeModemCount }?.takeIf { it > 0 })
                yes("eSIM", if (Build.VERSION.SDK_INT >= 28) has(PackageManager.FEATURE_TELEPHONY_EUICC) else null)
                add("Operator", phone.networkOperatorName)
            },
            facts("Nearby") {
                yes("Bluetooth", has(PackageManager.FEATURE_BLUETOOTH))
                yes("Bluetooth Low Energy", has(PackageManager.FEATURE_BLUETOOTH_LE))
                yes("NFC", has(PackageManager.FEATURE_NFC))
                yes("NFC payments", has(PackageManager.FEATURE_NFC_HOST_CARD_EMULATION))
                yes("Ultra-wideband", if (Build.VERSION.SDK_INT >= 31) has(PackageManager.FEATURE_UWB) else null)
                yes("Infrared remote", has(PackageManager.FEATURE_CONSUMER_IR))
                yes("Satellite positioning", has(PackageManager.FEATURE_LOCATION_GPS))
                yes("USB accessories (OTG)", has(PackageManager.FEATURE_USB_HOST))
            },
        )
    }

    fun summary(context: Context): String? {
        val wifi = context.applicationContext.getSystemService(WifiManager::class.java)
        return if (Build.VERSION.SDK_INT >= 30) generation { wifi.isWifiStandardSupported(it) }?.substringBefore(" (") else null
    }

    fun generation(supports: (Int) -> Boolean): String? = when {
        supports(8) -> "Wi-Fi 7 (802.11be)"
        supports(6) -> "Wi-Fi 6 (802.11ax)"
        supports(5) -> "Wi-Fi 5 (802.11ac)"
        supports(4) -> "Wi-Fi 4 (802.11n)"
        else -> null
    }

    fun signal(strength: Int): String = when {
        strength >= -55 -> "excellent"
        strength >= -67 -> "good"
        strength >= -75 -> "fair"
        else -> "weak"
    }

    private fun onWifi(context: Context): Boolean {
        val manager = context.getSystemService(ConnectivityManager::class.java)
        return manager.getNetworkCapabilities(manager.activeNetwork)?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true
    }
}
