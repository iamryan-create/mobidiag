package io.github.iamryan_create.mobidiag

import android.os.BatteryManager
import io.github.iamryan_create.mobidiag.probe.Amount
import io.github.iamryan_create.mobidiag.probe.BatteryState
import io.github.iamryan_create.mobidiag.probe.Boot
import io.github.iamryan_create.mobidiag.probe.Device

private val battery = BatteryState(
    percent = 78, status = BatteryManager.BATTERY_STATUS_CHARGING, plugged = BatteryManager.BATTERY_PLUGGED_AC, health = BatteryManager.BATTERY_HEALTH_GOOD,
    temperature = 31.4, voltage = 4212, current = 2650.0, charge = 3510.0, design = 5000.0, cycles = 212, technology = "Li-poly", untilFull = 1_500_000,
)

/** A phone that does not exist, for pictures and tests. */
val sample = Overview(
    name = "Sample Phone",
    system = "Android 16 · Sample UI 3",
    battery = battery,
    memory = Amount(11_600_000_000, 5_200_000_000),
    storage = Amount(256_000_000_000, 91_300_000_000),
    summaries = mapOf(
        Topic.Processor to "Snapdragon 8 Gen 2",
        Topic.Graphics to "Adreno 740",
        Topic.Memory to "12 GB, 256 GB of storage",
        Topic.Battery to "5000 mAh, 31.4 °C",
        Topic.Display to "3200 × 1440, up to 120 Hz",
        Topic.Cameras to "12.5 MP, 10 MP",
        Topic.Sensors to "38 sensors",
        Topic.Connections to "Wi-Fi 7",
        Topic.Security to "Patch of 2026-11-01",
        Topic.System to "Android 16, SMP-1",
    ),
    findings = Checks.run(battery.copy(charge = 3510.0), Amount(256_000_000_000, 91_300_000_000), Boot(true, 0, 1), 7),
    checking = false,
)

object SamplePhone : Phone {
    override fun overview(complete: Boolean) = sample

    override fun read(topic: Topic): List<Group> = when (topic) {
        Topic.Processor -> listOf(
            facts {
                add("Model", "Snapdragon 8 Gen 2")
                add("Maker's code", "SM8550")
                add("Cores", 8)
                add("Architecture", "arm64-v8a")
                yes("32-bit apps", true)
            },
            facts("1 × Cortex-X3") { add("Cores", "7"); add("Highest clock", "3.19 GHz"); add("Governor", "walt") },
            facts("4 × Cortex-A715") { add("Cores", "3–6"); add("Highest clock", "2.8 GHz"); add("Governor", "walt") },
        )
        Topic.Graphics -> listOf(
            facts { add("Model", "Adreno 740"); add("Family", "Adreno, by Qualcomm"); add("Maker", "Qualcomm") },
            facts("OpenGL ES") {
                add("Version", "3.2")
                add("Driver", "V@0676.32 (GIT@f6f3ba7b0e, I3c9ec8c1b5, 1690000000) (Date:07/22/23)")
                add("Largest texture", "16384 × 16384")
                add("Compressed textures", "ASTC, ETC2")
            },
            facts("Vulkan") { add("Version", "1.3.0"); add("Conformance", "2023-03-01"); yes("Compute", true) },
        )
        Topic.Battery -> listOf(
            facts("Condition") {
                add("The phone says", "Good", "This tells of heat and failures, not of wear.")
                add("Charge cycles", 212, "Counted by the battery, from Android 14.")
                add("Estimated condition", "90%", "Worked out from the two numbers above, so it can be off by several points. Android keeps the exact value from apps.")
            },
        )
        else -> listOf(facts { add("Example", topic.title) })
    }

    override fun devices() = listOf(
        Device("DualSense Wireless Controller", "Controller", R.drawable.ic_gamepad_2, facts { add("Kind", "Controller"); add("Maker and product", "054c:0ce6"); add("Sticks and triggers", "X, Y, Z, RZ, BRAKE, GAS, HAT_X, HAT_Y"); add("Battery", "80%") }, test = Test.Controller),
        Device("Travel Keyboard", "Keyboard", R.drawable.ic_keyboard, facts { add("Kind", "Keyboard"); add("Maker and product", "1209:0088"); add("Battery", "81%") }, test = Test.Keyboard),
        Device("USB-C headphones", "USB audio", R.drawable.ic_headphones, facts { add("Kind", "USB audio"); add("Used for", "Listening and talking") }),
    )

    override fun battery() = io.github.iamryan_create.mobidiag.sample.battery
    override fun clocks(): List<Long?> = listOf(1_200_000L, 902_400L, 1_804_800L, 499_200L, 1_996_800L, 2_803_200L, null, 3_187_200L)
    override fun highestClocks(): List<Long?> = List(3) { 2_016_000L } + List(4) { 2_803_200L } + 3_187_200L
}
