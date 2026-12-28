package io.github.iamryan_create.mobidiag

import android.view.KeyEvent
import android.view.MotionEvent
import io.github.iamryan_create.mobidiag.steam.SteamModel
import io.github.iamryan_create.mobidiag.steam.SteamOrders
import io.github.iamryan_create.mobidiag.steam.SteamReader
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Writes little-endian numbers where the reports have them. */
private fun ByteArray.put(at: Int, value: Int, size: Int = 2) = repeat(size) { this[at + it] = (value shr (8 * it)).toByte() }

/** A report of the 2026 model, as in struct TritonMTUNoQuat_t of SDL. */
internal fun steamReport(buttons: Int = 0, left: Pair<Int, Int> = 0 to 0, right: Pair<Int, Int> = 0 to 0, triggers: Pair<Int, Int> = 0 to 0, pad: Pair<Int, Int> = 0 to 0, number: Int = 0x42) =
    ByteArray(46).apply {
        put(0, number, 1)
        put(2, buttons, 4)
        put(6, triggers.first); put(8, triggers.second)
        put(10, left.first); put(12, left.second)
        put(14, right.first); put(16, right.second)
        val pads = if (number == 0x47) 20 else 18
        put(pads, pad.first); put(pads + 2, pad.second)
    }

class SteamTest {
    private fun near(expected: Float, actual: Float?) = assertEquals(expected, actual!!, 0.01f)

    @Test fun `the 2026 model`() {
        for (number in listOf(0x42, 0x45, 0x47)) {
            val reader = SteamReader(SteamModel.Second)
            assertTrue(reader.read(steamReport(0x01 or 0x4000 or 0x2000 or 0x02000000, 32767 to 16384, -32768 to 0, 32767 to 0, 16384 to -16384, number)))
            assertEquals(setOf(KeyEvent.KEYCODE_BUTTON_A, Keys.VIEW), reader.pressed)
            near(1f, reader.axes[MotionEvent.AXIS_X])
            near(-0.5f, reader.axes[MotionEvent.AXIS_Y]) // up is negative on Android
            near(-1f, reader.axes[MotionEvent.AXIS_Z])
            near(1f, reader.axes[MotionEvent.AXIS_LTRIGGER])
            near(0f, reader.axes[MotionEvent.AXIS_RTRIGGER])
            near(-1f, reader.axes[MotionEvent.AXIS_HAT_Y])
            near(0.5f, reader.axes[SteamReader.LEFT_PAD.first])
            near(0.5f, reader.axes[SteamReader.LEFT_PAD.second])
        }
    }

    @Test fun `the battery of the 2026 model`() {
        val reader = SteamReader(SteamModel.Second)
        assertFalse(reader.read(byteArrayOf(0x43, 2, 81) + ByteArray(12)))
        assertEquals(81 to true, reader.battery)
    }

    private fun first(buttons: Int, x: Int = 0, y: Int = 0, triggers: Pair<Int, Int> = 0 to 0) = ByteArray(64).apply {
        put(0, 1); put(2, 1, 1); put(3, 60, 1)
        put(8, buttons, 3)
        put(11, triggers.first, 1); put(12, triggers.second, 1)
        put(16, x); put(18, y)
    }

    @Test fun `the 2015 model by cable`() {
        val reader = SteamReader(SteamModel.First)
        assertTrue(reader.read(first(0x80 or 0x8000, 32767, -16384, 255 to 0)))
        assertEquals(setOf(KeyEvent.KEYCODE_BUTTON_A, Keys.GRIP_LEFT), reader.pressed)
        near(1f, reader.axes[MotionEvent.AXIS_X])
        near(0.5f, reader.axes[MotionEvent.AXIS_Y])
        near(1f, reader.axes[MotionEvent.AXIS_LTRIGGER])

        // The same place in the report is the touchpad while a finger is on it, and then the stick rests.
        assertTrue(reader.read(first(0x080000, 16384, 0)))
        near(0f, reader.axes[MotionEvent.AXIS_X])
        near(0.48f, reader.axes[SteamReader.LEFT_PAD.first])

        // The press of the stick is sent as that of the touchpad.
        reader.read(first(0x020000))
        assertEquals(setOf(KeyEvent.KEYCODE_BUTTON_THUMBL), reader.pressed)

        assertFalse(reader.read(byteArrayOf(1, 0, 3, 1, 2))) // the receiver says that a controller came
        assertFalse(reader.read(byteArrayOf(1, 0, 1)))
    }

    @Test fun `the 2015 model over Bluetooth`() {
        val reader = SteamReader(SteamModel.First)
        // Buttons, triggers and stick changed.
        val report = ByteArray(18).apply { put(0, 0xb4, 1); put(2, 0x20, 3); put(5, 0, 1); put(6, 255, 1); put(7, -32768); put(9, 0) }
        assertTrue(reader.read(reader.segment(byteArrayOf(0xc0.toByte()) + report)!!))
        assertEquals(setOf(KeyEvent.KEYCODE_BUTTON_B), reader.pressed)
        near(1f, reader.axes[MotionEvent.AXIS_RTRIGGER])
        near(-1f, reader.axes[MotionEvent.AXIS_X])

        // Two pieces make one report; a piece out of turn is dropped.
        val long = ByteArray(36) { it.toByte() }
        assertNull(reader.segment(byteArrayOf(0x80.toByte()) + long.copyOf(18)))
        assertArrayEquals(long, reader.segment(byteArrayOf(0xc1.toByte()) + long.copyOfRange(18, 36)))
        assertNull(reader.segment(byteArrayOf(0xc1.toByte()) + long.copyOfRange(18, 36)))
    }

    @Test fun `orders over Bluetooth are cut into pieces`() {
        val pieces = SteamOrders.pieces(ByteArray(20) { (it + 1).toByte() })
        assertEquals(listOf(19, 19), pieces.map { it.size })
        assertEquals(listOf(0x80, 0xc1), pieces.map { it[0].toInt() and 0xff })
        assertEquals(listOf<Byte>(19, 20, 0), pieces[1].slice(1..3))
    }

    @Test fun `which controllers are meant`() {
        assertEquals(SteamModel.First, SteamModel.of(0x28de, 0x1102))
        assertEquals(SteamModel.Second, SteamModel.of(0x28de, 0x1304))
        assertNull(SteamModel.of(0x28de, 0x1205)) // the Steam Deck
        assertNull(SteamModel.of(0x054c, 0x1302))
        assertEquals(SteamModel.Second, SteamModel.of("Steam Ctrl 1234"))
        assertNull(SteamModel.of("Steam Deck"))
    }
}
