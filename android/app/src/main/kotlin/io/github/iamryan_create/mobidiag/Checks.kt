package io.github.iamryan_create.mobidiag

import android.os.BatteryManager
import io.github.iamryan_create.mobidiag.probe.Amount
import io.github.iamryan_create.mobidiag.probe.BatteryState
import io.github.iamryan_create.mobidiag.probe.Boot

/** What deserves attention, worst first. Nothing is said about what the phone does not tell. */
object Checks {
    fun run(battery: BatteryState, storage: Amount, boot: Boot?, patchMonths: Long?, rooted: Boolean = false): List<Finding> = buildList {
        val estimate = battery.estimate
        when {
            battery.health in failures -> add(Finding(Level.Critical, "The battery reports a fault", "Have it looked at, and stop charging it if it swells or gets hot."))
            estimate != null && estimate < 70 -> add(Finding(Level.Warning, "The battery seems worn", "It holds about $estimate% of its design capacity. This is an estimate."))
            estimate != null && estimate < 80 -> add(Finding(Level.Info, "The battery shows its age", "It holds about $estimate% of its design capacity. This is an estimate."))
            battery.health == BatteryManager.BATTERY_HEALTH_GOOD -> add(Finding(Level.Good, "The battery reports no fault", estimate?.let { "It holds about $it% of its design capacity." } ?: "This phone does not tell apps how worn it is."))
        }
        battery.temperature?.let {
            if (it >= 45) add(Finding(Level.Critical, "The battery is too hot", "${it.short()} °C. Unplug it and let it cool down."))
            else if (it >= 40) add(Finding(Level.Warning, "The battery is warm", "${it.short()} °C. Heat wears it faster."))
        }
        if (storage.total > 0) {
            val free = storage.free.storage()
            when {
                storage.share >= 0.95f -> add(Finding(Level.Critical, "The storage is almost full", "$free left. Updates and apps may fail."))
                storage.share >= 0.88f -> add(Finding(Level.Warning, "The storage is filling up", "$free left. The phone can get slower."))
                else -> add(Finding(Level.Good, "There is room in the storage", "$free left."))
            }
        }
        if (boot != null) {
            if (boot.locked && boot.state == 0) add(Finding(Level.Good, "The bootloader is locked", "The phone started its maker's own system."))
            else if (boot.locked) add(Finding(Level.Info, "Another system is installed", "The bootloader is locked, but the system is not the maker's. If you did not install it, ask why."))
            else add(Finding(Level.Warning, "The bootloader is unlocked", "The system may have been changed. If you are buying this phone, ask why."))
        }
        if (patchMonths != null) {
            when {
                patchMonths >= 12 -> add(Finding(Level.Warning, "No security update for $patchMonths months", "Look for one in the settings. If there is none, the maker may have stopped."))
                patchMonths >= 6 -> add(Finding(Level.Info, "The last security update is $patchMonths months old", "Look for a new one in the settings."))
                else -> add(Finding(Level.Good, "Security updates are recent", if (patchMonths == 0L) "Less than a month old." else "$patchMonths months old."))
            }
        }
        if (rooted) add(Finding(Level.Warning, "There are signs of root", "Apps can get full control of this phone."))
    }.sortedByDescending { it.level }

    private val failures = setOf(BatteryManager.BATTERY_HEALTH_DEAD, BatteryManager.BATTERY_HEALTH_OVER_VOLTAGE, BatteryManager.BATTERY_HEALTH_UNSPECIFIED_FAILURE)
}
