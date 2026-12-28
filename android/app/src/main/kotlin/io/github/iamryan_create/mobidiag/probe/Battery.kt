package io.github.iamryan_create.mobidiag.probe

import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager
import android.os.Build
import io.github.iamryan_create.mobidiag.Group
import io.github.iamryan_create.mobidiag.attempt
import io.github.iamryan_create.mobidiag.facts
import io.github.iamryan_create.mobidiag.short
import kotlin.math.abs
import kotlin.math.roundToInt

/** [current] in milliamperes, positive while charging; [charge] is what is in it now, in milliampere-hours. */
data class BatteryState(
    val percent: Int,
    val status: Int,
    val plugged: Int,
    val health: Int,
    val temperature: Double?,
    val voltage: Int?,
    val current: Double?,
    val charge: Double?,
    val design: Double?,
    val cycles: Int?,
    val technology: String?,
    val untilFull: Long?,
) {
    val charging get() = status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL
    val watts get() = if (voltage != null && current != null) voltage * current / 1e6 else null

    /** What a full charge holds, worked out from what is in it now. It means little when the battery is nearly empty. */
    val full get() = charge?.takeIf { percent >= 20 }?.let { it / percent * 100 }

    /** A guess: the counter drifts, and the design value is what the maker wrote in the system. */
    val estimate: Int? get() {
        val share = (full ?: return null) / (design ?: return null) * 100
        return share.roundToInt().takeIf { it in 40..115 }?.coerceAtMost(100)
    }
}

object Battery {
    fun state(context: Context): BatteryState {
        val said = context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val manager = context.getSystemService(BatteryManager::class.java)
        fun extra(name: String) = said?.getIntExtra(name, -1)?.takeIf { it >= 0 }
        fun property(id: Int) = attempt { manager.getIntProperty(id) }?.takeIf { it != Int.MIN_VALUE && it != 0 }
        val status = extra(BatteryManager.EXTRA_STATUS) ?: BatteryManager.BATTERY_STATUS_UNKNOWN
        val scale = extra(BatteryManager.EXTRA_SCALE)?.takeIf { it > 0 } ?: 100
        return BatteryState(
            percent = (extra(BatteryManager.EXTRA_LEVEL) ?: 0) * 100 / scale,
            status = status,
            plugged = extra(BatteryManager.EXTRA_PLUGGED) ?: 0,
            health = extra(BatteryManager.EXTRA_HEALTH) ?: BatteryManager.BATTERY_HEALTH_UNKNOWN,
            temperature = said?.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, 0)?.takeIf { it != 0 }?.let { it / 10.0 },
            voltage = extra(BatteryManager.EXTRA_VOLTAGE)?.let(::millivolts),
            current = property(BatteryManager.BATTERY_PROPERTY_CURRENT_NOW)?.let {
                milliamperes(it, status == BatteryManager.BATTERY_STATUS_CHARGING)
            },
            charge = property(BatteryManager.BATTERY_PROPERTY_CHARGE_COUNTER)?.takeIf { it > 0 }?.let(::milliampereHours),
            design = design(context),
            cycles = if (Build.VERSION.SDK_INT >= 34) extra(BatteryManager.EXTRA_CYCLE_COUNT)?.takeIf { it > 0 } else null,
            technology = said?.getStringExtra(BatteryManager.EXTRA_TECHNOLOGY),
            untilFull = if (Build.VERSION.SDK_INT >= 28) attempt { manager.computeChargeTimeRemaining() }?.takeIf { it > 0 } else null,
        )
    }

    /** Some phones say volts or microvolts. */
    fun millivolts(raw: Int): Int? = when (raw) {
        in 2..20 -> raw * 1000
        in 2_000..20_000 -> raw
        in 2_000_000..20_000_000 -> raw / 1000
        else -> null
    }

    /**
     * Android asks for microamperes, but many phones say milliamperes, and makers do not agree on the sign.
     * No phone draws less than 10 mA with its display on, so a small number is in milliamperes.
     */
    fun milliamperes(raw: Int, charging: Boolean): Double {
        val size = if (abs(raw.toLong()) < 10_000) abs(raw.toDouble()) else abs(raw / 1000.0)
        return if (charging) size else -size
    }

    fun milliampereHours(raw: Int): Double = if (raw < 50_000) raw.toDouble() else raw / 1000.0

    /** What the maker wrote in the system. There is no public call for it. */
    @SuppressLint("PrivateApi")
    private fun design(context: Context): Double? = attempt {
        val type = Class.forName("com.android.internal.os.PowerProfile")
        val profile = type.getConstructor(Context::class.java).newInstance(context)
        type.getMethod("getBatteryCapacity").invoke(profile) as Double
    }?.takeIf { it > 1000 }

    fun health(code: Int): String? = when (code) {
        BatteryManager.BATTERY_HEALTH_GOOD -> "Good"
        BatteryManager.BATTERY_HEALTH_OVERHEAT -> "Too hot"
        BatteryManager.BATTERY_HEALTH_COLD -> "Too cold"
        BatteryManager.BATTERY_HEALTH_DEAD -> "Dead"
        BatteryManager.BATTERY_HEALTH_OVER_VOLTAGE -> "Voltage too high"
        BatteryManager.BATTERY_HEALTH_UNSPECIFIED_FAILURE -> "Failure"
        else -> null
    }

    fun status(state: BatteryState): String = when (state.status) {
        BatteryManager.BATTERY_STATUS_CHARGING -> "Charging"
        BatteryManager.BATTERY_STATUS_FULL -> "Full"
        else -> if (state.plugged != 0) "Plugged in, not charging" else "On battery"
    }

    fun read(context: Context): List<Group> {
        val state = state(context)
        return listOf(
            facts("Now") {
                add("Charge", "${state.percent}%")
                add("State", status(state))
                add(
                    "Charger",
                    when (state.plugged) {
                        BatteryManager.BATTERY_PLUGGED_AC -> "Wall charger"
                        BatteryManager.BATTERY_PLUGGED_USB -> "USB"
                        BatteryManager.BATTERY_PLUGGED_WIRELESS -> "Wireless"
                        8 -> "Dock"
                        else -> null
                    },
                )
                add("Power", state.watts?.let { "${it.short(2)} W" })
                add("Current", state.current?.let { "${it.roundToInt()} mA" }, "The whole phone's, so the display counts too.")
                add("Voltage", state.voltage?.let { "${(it / 1000.0).short(3)} V" })
                add("Temperature", state.temperature?.let { "${it.short()} °C" })
                add("Time to full", state.untilFull?.let { "${it / 60_000} min" })
            },
            facts("Condition") {
                add("The phone says", health(state.health), "This tells of heat and failures, not of wear.")
                add("Charge cycles", state.cycles, "Counted by the battery, from Android 14.")
                add("Design capacity", state.design?.let { "${it.roundToInt()} mAh" }, "What the maker wrote in the system. On some phones it is wrong.")
                add("In it now", state.charge?.let { "${it.roundToInt()} mAh" })
                add("A full charge holds about", state.full?.let { "${it.roundToInt()} mAh" })
                add(
                    "Estimated condition",
                    state.estimate?.let { "$it%" },
                    "Worked out from the two numbers above, so it can be off by several points. Android keeps the exact value from apps.",
                )
                add("Chemistry", state.technology)
            },
        )
    }
}
