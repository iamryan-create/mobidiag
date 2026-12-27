package io.github.iamryan_create.mobidiag.probe

import android.app.KeyguardManager
import android.app.admin.DevicePolicyManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.PowerManager
import android.os.SystemClock
import android.provider.Settings
import io.github.iamryan_create.mobidiag.Group
import io.github.iamryan_create.mobidiag.attempt
import io.github.iamryan_create.mobidiag.facts
import java.io.File
import java.text.DateFormat
import java.time.LocalDate
import java.time.temporal.ChronoUnit
import java.util.Date

object Software {
    val boot: Boot? by lazy { attempt { Attestation.ask() } }

    /** The name in the settings, such as "Xiaomi 14T Pro", or the maker and the model. */
    fun name(context: Context): String {
        val sold = properties["ro.product.marketname"] ?: properties["ro.config.marketing_name"] ?: properties["ro.product.odm.marketname"]
        val maker = Build.MANUFACTURER.replaceFirstChar(Char::uppercase)
        val model = sold ?: Build.MODEL
        return if (sold != null || model.startsWith(maker, ignoreCase = true) || maker == "Unknown") model else "$maker $model"
    }

    fun system(context: Context): List<Group> = listOf(
        facts("Phone") {
            add("Name", name(context))
            add("Maker", Build.MANUFACTURER)
            add("Brand", Build.BRAND.takeIf { !it.equals(Build.MANUFACTURER, ignoreCase = true) })
            add("Model", Build.MODEL)
            add("Code name", Build.DEVICE)
            add("Board", Build.BOARD)
            if (Build.VERSION.SDK_INT >= 31) add("Variant", Build.SKU.takeIf { it != Build.UNKNOWN })
        },
        facts("Android") {
            add("Version", "${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})")
            add("Interface", interfaceName())
            add("Build", Build.DISPLAY)
            add("Built on", DateFormat.getDateInstance(DateFormat.LONG).format(Date(Build.TIME)))
            add("Kernel", System.getProperty("os.version"))
            add("First Android", properties["ro.product.first_api_level"]?.toIntOrNull()?.let { "API $it" }, "The version it was sold with.")
            yes("Updates while in use", properties["ro.build.ab_update"]?.let { it == "true" })
            add("Google Play system", attempt { context.packageManager.getPackageInfo("com.google.android.modulemetadata", 0).versionName })
            add("On since", DateFormat.getDateTimeInstance().format(Date(System.currentTimeMillis() - SystemClock.elapsedRealtime())))
        },
        facts("Heat") {
            if (Build.VERSION.SDK_INT >= 29) add("State", heat(context.getSystemService(PowerManager::class.java).currentThermalStatus))
        },
    )

    fun security(context: Context): List<Group> {
        val packages = context.packageManager
        return listOf(
            facts("Start-up") {
                val boot = boot
                yes("Bootloader locked", boot?.locked)
                add("System", boot?.let { Attestation.state(it.state) })
                add("Checked by", boot?.let { Attestation.chip(it.level) }, "The phone's own word: this app does not check it against Google's list of keys.")
                if (boot == null) add("Bootloader", "The phone does not tell apps")
            },
            facts("Updates") {
                add("Security patch", Build.VERSION.SECURITY_PATCH)
                add("Age", age(Build.VERSION.SECURITY_PATCH, LocalDate.now())?.let { "$it months" })
            },
            facts("Protection") {
                yes("Screen lock set", context.getSystemService(KeyguardManager::class.java).isDeviceSecure)
                add(
                    "Encryption",
                    when (context.getSystemService(DevicePolicyManager::class.java).storageEncryptionStatus) {
                        DevicePolicyManager.ENCRYPTION_STATUS_ACTIVE_PER_USER -> "Yes, for each user"
                        DevicePolicyManager.ENCRYPTION_STATUS_ACTIVE, DevicePolicyManager.ENCRYPTION_STATUS_ACTIVE_DEFAULT_KEY -> "Yes"
                        DevicePolicyManager.ENCRYPTION_STATUS_INACTIVE -> "Off"
                        else -> "Not supported"
                    },
                )
                yes("Fingerprint", packages.hasSystemFeature(PackageManager.FEATURE_FINGERPRINT))
                if (Build.VERSION.SDK_INT >= 29) yes("Face", packages.hasSystemFeature(PackageManager.FEATURE_FACE))
                if (Build.VERSION.SDK_INT >= 28) yes("Security chip (StrongBox)", packages.hasSystemFeature(PackageManager.FEATURE_STRONGBOX_KEYSTORE))
                yes("Developer options", setting(context, Settings.Global.DEVELOPMENT_SETTINGS_ENABLED))
                yes("USB debugging", setting(context, Settings.Global.ADB_ENABLED))
                add("Root", if (rooted()) "Signs of it" else "No signs", "Root that hides itself is not found this way.")
            },
        )
    }

    fun age(patch: String, today: LocalDate): Long? = attempt { ChronoUnit.MONTHS.between(LocalDate.parse(patch), today) }?.coerceAtLeast(0)

    fun interfaceName(all: Map<String, String> = properties): String? = when {
        "ro.mi.os.version.name" in all -> "HyperOS ${all["ro.mi.os.version.incremental"] ?: all["ro.mi.os.version.name"]}"
        "ro.miui.ui.version.name" in all -> "MIUI ${all["ro.miui.ui.version.name"]}"
        "ro.build.version.oneui" in all -> all["ro.build.version.oneui"]?.toIntOrNull()?.let { "One UI ${it / 10000}.${it / 100 % 100}" }
        "ro.lineage.version" in all -> "LineageOS ${all["ro.lineage.version"]}"
        "ro.build.version.oplusrom" in all -> "ColorOS, OxygenOS or realme UI ${all["ro.build.version.oplusrom"]}"
        "ro.nothing.version.id" in all -> "Nothing OS ${all["ro.nothing.version.id"]}"
        else -> null
    }

    fun heat(status: Int): String = when (status) {
        PowerManager.THERMAL_STATUS_NONE -> "Cool enough"
        PowerManager.THERMAL_STATUS_LIGHT -> "Slightly warm"
        PowerManager.THERMAL_STATUS_MODERATE -> "Warm: it starts to slow down"
        PowerManager.THERMAL_STATUS_SEVERE -> "Hot: it slows down"
        else -> "Too hot"
    }

    private fun setting(context: Context, name: String) = attempt { Settings.Global.getInt(context.contentResolver, name, 0) != 0 }

    fun rooted() = "test-keys" in Build.TAGS.orEmpty() ||
        listOf("/system/bin/su", "/system/xbin/su", "/sbin/su", "/product/bin/su", "/debug_ramdisk/su").any { attempt { File(it).exists() } == true }
}
