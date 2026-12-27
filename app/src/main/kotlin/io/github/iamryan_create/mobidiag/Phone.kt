package io.github.iamryan_create.mobidiag

import android.content.Context
import io.github.iamryan_create.mobidiag.probe.Amount
import io.github.iamryan_create.mobidiag.probe.Attached
import io.github.iamryan_create.mobidiag.probe.Battery
import io.github.iamryan_create.mobidiag.probe.BatteryState
import io.github.iamryan_create.mobidiag.probe.Boot
import io.github.iamryan_create.mobidiag.probe.Cameras
import io.github.iamryan_create.mobidiag.probe.Connections
import io.github.iamryan_create.mobidiag.probe.Device
import io.github.iamryan_create.mobidiag.probe.Graphics
import io.github.iamryan_create.mobidiag.probe.Memory
import io.github.iamryan_create.mobidiag.probe.Processor
import io.github.iamryan_create.mobidiag.probe.Screen
import io.github.iamryan_create.mobidiag.probe.Sensors
import io.github.iamryan_create.mobidiag.probe.Software
import io.github.iamryan_create.mobidiag.probe.Sound
import android.os.Build
import android.view.Display
import java.time.LocalDate

/** What the first page shows. [checking] is true while the security chip is still being asked. */
data class Overview(
    val name: String,
    val system: String,
    val battery: BatteryState,
    val memory: Amount,
    val storage: Amount,
    val summaries: Map<Topic, String>,
    val findings: List<Finding>,
    val checking: Boolean,
)

/** Where the pages get their data from; the tests give them a phone that does not exist. */
interface Phone {
    fun overview(complete: Boolean): Overview
    fun read(topic: Topic): List<Group>
    fun devices(): List<Device>
    fun battery(): BatteryState
    fun clocks(): List<Long?>
    fun highestClocks(): List<Long?>
}

class ThisPhone(private val context: Context) : Phone {
    override fun overview(complete: Boolean): Overview {
        val battery = Battery.state(context)
        val storage = Memory.storage(context)
        val boot: Boot? = if (complete) Software.boot else null
        return Overview(
            name = Software.name(context),
            system = listOfNotNull("Android ${Build.VERSION.RELEASE}", Software.interfaceName()).joinToString(" · "),
            battery = battery,
            memory = Memory.ram(context),
            storage = storage,
            summaries = Topic.entries.mapNotNull { topic -> attempt { summary(topic, battery) }?.let { topic to it } }.toMap(),
            findings = Checks.run(battery, storage, boot, Software.age(Build.VERSION.SECURITY_PATCH, LocalDate.now()), Software.rooted()),
            checking = !complete,
        )
    }

    private fun summary(topic: Topic, battery: BatteryState): String? = when (topic) {
        Topic.Processor -> Processor.name()
        Topic.Graphics -> Graphics.gpu?.let { Graphics.name(it.renderer) }
        Topic.Memory -> "${Memory.sold(Memory.ram(context).total)} GB, ${Memory.storage(context).total.storage()} of storage"
        Topic.Battery -> listOfNotNull(battery.design?.let { "${it.toInt()} mAh" }, battery.temperature?.let { "${it.short()} °C" }).joinToString()
        Topic.Display -> Screen.displays(context).first { it.displayId == Display.DEFAULT_DISPLAY }.let { display ->
            "${maxOf(display.mode.physicalWidth, display.mode.physicalHeight)} × ${minOf(display.mode.physicalWidth, display.mode.physicalHeight)}, " +
                "up to ${display.supportedModes.maxOf { it.refreshRate }.toDouble().short(0)} Hz"
        }
        Topic.Cameras -> Cameras.summary(context)
        Topic.Sensors -> Sensors.summary(context)
        Topic.Connections -> Connections.summary(context)
        Topic.Sound -> null
        Topic.Security -> "Patch of ${Build.VERSION.SECURITY_PATCH}"
        Topic.System -> "Android ${Build.VERSION.RELEASE}, ${Build.MODEL}"
    }

    override fun read(topic: Topic): List<Group> = attempt {
        when (topic) {
            Topic.Processor -> Processor.read()
            Topic.Graphics -> Graphics.read(context)
            Topic.Memory -> Memory.read(context)
            Topic.Battery -> Battery.read(context)
            Topic.Display -> Screen.read(context)
            Topic.Cameras -> Cameras.read(context)
            Topic.Sensors -> Sensors.read(context)
            Topic.Connections -> Connections.read(context)
            Topic.Sound -> Sound.read(context)
            Topic.Security -> Software.security(context)
            Topic.System -> Software.system(context)
        }
    }?.filter { it.facts.isNotEmpty() } ?: listOf(facts { add("Error", "This phone did not answer") })

    override fun devices(): List<Device> = attempt { Attached.read(context) }.orEmpty()
    override fun battery(): BatteryState = Battery.state(context)
    override fun clocks(): List<Long?> = Processor.clocks()
    override fun highestClocks(): List<Long?> = Processor.highest()
}
