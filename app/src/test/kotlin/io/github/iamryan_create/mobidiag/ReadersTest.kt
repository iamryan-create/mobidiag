package io.github.iamryan_create.mobidiag

import android.os.BatteryManager
import io.github.iamryan_create.mobidiag.probe.Attached
import io.github.iamryan_create.mobidiag.probe.Attestation
import io.github.iamryan_create.mobidiag.probe.Battery
import io.github.iamryan_create.mobidiag.probe.Cameras
import io.github.iamryan_create.mobidiag.probe.ChipNames
import io.github.iamryan_create.mobidiag.probe.Cluster
import io.github.iamryan_create.mobidiag.probe.Connections
import io.github.iamryan_create.mobidiag.probe.Graphics
import io.github.iamryan_create.mobidiag.probe.Memory
import io.github.iamryan_create.mobidiag.probe.Processor
import io.github.iamryan_create.mobidiag.probe.Screen
import io.github.iamryan_create.mobidiag.probe.Software
import io.github.iamryan_create.mobidiag.probe.parseProperties
import io.github.iamryan_create.mobidiag.ui.isNear
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class ReadersTest {
    private val info = """
        processor	: 0
        Features	: fp asimd aes sha2 asimddp
        CPU implementer	: 0x41
        CPU part	: 0xd46

        processor	: 1
        CPU implementer	: 0x51
        CPU part	: 0x001
    """.trimIndent()

    @Test fun `cores are read and named`() {
        val parts = Processor.parts(info)
        assertEquals(mapOf(0 to (0x41 to 0xd46), 1 to (0x51 to 0x001)), parts)
        assertEquals("Cortex-A510", Processor.coreName(0x41, 0xd46))
        assertEquals("Oryon", Processor.coreName(0x51, 1))
        assertEquals("Core 0x41/0xfff", Processor.coreName(0x41, 0xfff))
        assertEquals(listOf("fp", "asimd", "aes", "sha2", "asimddp"), Processor.features(info))
    }

    @Test fun `equal cores are put together, the fastest first`() {
        fun core(id: Int, name: String, top: Long) = Cluster(name, listOf(id), 300_000, top, "walt")
        val groups = Processor.group((0..2).map { core(it, "Cortex-A510", 2_016_000) } + (3..6).map { core(it, "Cortex-A715", 2_803_200) } + core(7, "Cortex-X3", 3_187_200))
        assertEquals(listOf("Cortex-X3", "Cortex-A715", "Cortex-A510"), groups.map { it.name })
        assertEquals("3–6", Processor.span(groups[1].cores))
        assertEquals("0–1, 4", Processor.span(listOf(4, 0, 1)))
    }

    @Test fun `chips have their commercial name, or none`() {
        assertEquals("Snapdragon 8 Gen 2", ChipNames.of("SM8550-AB"))
        assertEquals("Dimensity 9000 or 9000+", ChipNames.of("MT6983Z/CZA"))
        assertEquals("Google Tensor G2", ChipNames.of("Tensor G2"))
        assertNull(ChipNames.of("SM9999"))
    }

    @Test fun `graphics processors are named as their drivers do`() {
        assertEquals("Adreno 740", Graphics.name("Adreno (TM) 740"))
        assertEquals("Adreno, by Qualcomm", Graphics.family("Adreno (TM) 740"))
        assertEquals("Mali-G715 MC7", Graphics.name("Mali-G715 MC7"))
        assertEquals(7, Graphics.cores("Mali-G715 MC7"))
        assertNull(Graphics.cores("Mali-G78"))
        assertTrue(Graphics.family("Mali-G720-Immortalis MC12")!!.startsWith("Immortalis"))
        assertEquals("Adreno 830", Graphics.name("ANGLE (Qualcomm, Vulkan 1.3.284 (Adreno (TM) 830 (0x44050001)), Qualcomm Technologies Inc. Adreno Vulkan Driver)"))
        assertEquals("Xclipse 940", Graphics.name("ANGLE (Samsung Xclipse 940) on Vulkan 1.3.264"))
        assertEquals("1.3.0", Graphics.vulkan(0x403000))
        assertEquals("2024-03-01", Graphics.conformance(0x07E80301))
    }

    @Test fun `battery numbers come in several units`() {
        assertEquals(1500.0, Battery.milliamperes(1_500_000, charging = true), 0.0)
        assertEquals(1500.0, Battery.milliamperes(-1500, charging = true), 0.0)
        assertEquals(-420.0, Battery.milliamperes(420_000, charging = false), 0.0)
        assertEquals(4123, Battery.millivolts(4123))
        assertEquals(4123, Battery.millivolts(4_123_000))
        assertEquals(4000, Battery.millivolts(4))
        assertNull(Battery.millivolts(0))
        assertEquals(3200.0, Battery.milliampereHours(3_200_000), 0.0)
        assertEquals(3200.0, Battery.milliampereHours(3200), 0.0)
    }

    @Test fun `condition is estimated only where it makes sense`() {
        assertEquals(90, sample.battery.estimate)
        assertNull(sample.battery.copy(percent = 10).estimate)
        assertNull(sample.battery.copy(design = null).estimate)
        assertNull(sample.battery.copy(charge = 100.0).estimate)
        assertEquals(100, sample.battery.copy(charge = sample.battery.design!! * 0.80).copy(percent = 78).estimate)
    }

    @Test fun `memory is rounded to the size on the box`() {
        assertEquals(8, Memory.sold(7_600_000_000))
        assertEquals(12, Memory.sold(11_500_000_000))
        assertEquals(6, Memory.sold(5_900_000_000))
        assertEquals(mapOf("MemTotal" to 1024L, "SwapTotal" to 2048L), Memory.table("MemTotal:  1 kB\nSwapTotal:    2 kB\n"))
    }

    @Test fun `displays, cameras, radio and usb`() {
        assertEquals("60, 90, 120 Hz", Screen.rates(listOf(120.00001f, 60f, 59.99f, 90f)))
        assertEquals(24, Cameras.equivalent(6.81f, 9.8f, 7.3f))
        assertEquals("Wi-Fi 6 (802.11ax)", Connections.generation { it <= 6 })
        assertEquals("Drive or card reader", Attached.usbKind(setOf(0, 8)))
        assertEquals("USB device", Attached.usbKind(setOf(255)))
    }

    @Test fun `a question without an answer does not lose the others`() {
        val group = facts { add("One", 1); error("no answer") }
        assertEquals(listOf("One"), group.facts.map { it.label })
    }

    @Test fun `five centimetres is far`() {
        assertEquals(false, isNear(5f, 5f))
        assertTrue(isNear(0f, 5f))
        assertEquals(false, isNear(8f, 10f))
        assertEquals(false, isNear(1f, 1f))
    }

    @Test fun `system properties`() {
        val all = parseProperties("[ro.a]: [one]\n[ro.empty]: []\n[ro.build.version.oneui]: [60101]\n")
        assertEquals("one", all["ro.a"])
        assertTrue("ro.empty" !in all)
        assertEquals("One UI 6.1", Software.interfaceName(all))
        assertEquals(3L, Software.age("2026-09-05", LocalDate.of(2026, 12, 27)))
        assertNull(Software.age("unknown", LocalDate.of(2026, 12, 27)))
    }

    private fun der(tag: Int, vararg parts: ByteArray): ByteArray {
        val body = parts.fold(ByteArray(0)) { all, part -> all + part }
        val size = if (body.size < 128) byteArrayOf(body.size.toByte()) else byteArrayOf(0x82.toByte(), (body.size shr 8).toByte(), body.size.toByte())
        // 704 needs the long form of the tag: 0xbf 0x85 0x40.
        val head = if (tag == 704) byteArrayOf(0xbf.toByte(), 0x85.toByte(), 0x40) else byteArrayOf(tag.toByte())
        return head + size + body
    }

    private fun attestation(locked: Boolean, state: Int): ByteArray {
        val root = der(704, der(0x30, der(4, ByteArray(32)), der(1, byteArrayOf(if (locked) -1 else 0)), der(10, byteArrayOf(state.toByte())), der(4, ByteArray(32))))
        val before = der(0xa1, der(0x31, der(2, byteArrayOf(2))))
        fun number(value: Int, tag: Int = 2) = der(tag, byteArrayOf(value.toByte()))
        return der(4, der(0x30, number(100), number(1, 10), number(100), number(1, 10), der(4, ByteArray(8)), der(4), der(0x30), der(0x30, before, root)))
    }

    @Test fun `the certificate tells whether the bootloader is locked`() {
        val locked = Attestation.parse(attestation(locked = true, state = 0))!!
        assertTrue(locked.locked)
        assertEquals(0, locked.state)
        assertEquals(1, locked.level)
        assertEquals(false, Attestation.parse(attestation(locked = false, state = 2))!!.locked)
    }

    @Test fun `broken certificates do not crash`() {
        val good = attestation(locked = true, state = 0)
        for (size in 0 until good.size) attempt { Attestation.parse(good.copyOf(size)) }
    }

    @Test fun `findings come worst first`() {
        val found = Checks.run(sample.battery.copy(health = BatteryManager.BATTERY_HEALTH_DEAD), sample.storage, null, 14)
        assertEquals(listOf(Level.Critical, Level.Warning, Level.Good), found.map { it.level })
        assertTrue(Checks.run(sample.battery, sample.storage, null, null).all { it.level == Level.Good })
    }

    @Test fun `drift is measured from the centre`() {
        assertNull(Drift.of(emptyList()))
        assertEquals(Level.Good, Drift.of(listOf(0.01f to 0.01f, 0.02f to -0.01f))!!.level)
        assertEquals(50f, Drift.of(List(4) { 0.3f to 0.4f })!!.percent, 0.01f)
    }

    @Test fun `the report holds everything once`() {
        val text = Report.text("today", "0.1.0", sample, Topic.entries.map { it to SamplePhone.read(it) }, SamplePhone.devices(), mapOf(io.github.iamryan_create.mobidiag.Test.Touch to true))
        assertTrue("Adreno 740" in text)
        assertTrue("Touch: works" in text)
        assertTrue("DualSense" in text)
        assertTrue("[good]" in text)
    }
}
