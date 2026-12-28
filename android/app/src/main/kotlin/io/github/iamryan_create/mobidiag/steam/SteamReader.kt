package io.github.iamryan_create.mobidiag.steam

import android.view.KeyEvent
import android.view.MotionEvent
import io.github.iamryan_create.mobidiag.Keys
import kotlin.math.cos
import kotlin.math.sin

/** Valve's two controllers. Without Steam both act as a mouse and a keyboard, so Android has no gamepad to offer. */
enum class SteamModel(val title: String) {
    First("Steam Controller (2015)"),
    Second("Steam Controller (2026)"),
    ;

    companion object {
        const val VALVE = 0x28de

        fun of(vendor: Int, product: Int): SteamModel? = when {
            vendor != VALVE -> null
            product == 0x1102 || product == 0x1106 || product == 0x1142 -> First
            product in 0x1302..0x1305 -> Second
            else -> null
        }

        /** By the name a controller has among the Bluetooth devices. */
        fun of(name: String?): SteamModel? = when {
            name == "SteamController" -> First
            name?.startsWith("Steam Ctrl") == true -> Second
            else -> null
        }

        /** The receivers, which stay silent until a controller is switched on. */
        fun receiver(product: Int) = product == 0x1142 || product == 0x1304 || product == 0x1305
    }
}

/**
 * What the reports of a Steam Controller mean. The layouts are those of the Linux driver hid-steam and of SDL.
 * A report begins with its number, as over USB; [segment] puts one together from the pieces sent over Bluetooth.
 */
class SteamReader(private val model: SteamModel) {
    var buttons = 0L
        private set
    val axes = mutableMapOf<Int, Float>()

    /** The charge in percent and whether it is charging. */
    var battery: Pair<Int, Boolean>? = null
        private set

    val pressed: Set<Int> get() = (if (model == SteamModel.First) first else second).mapNotNull { (bit, key) -> key.takeIf { buttons and bit != 0L } }.toSet()

    /** Whether the report said something about sticks and buttons. */
    fun read(report: ByteArray): Boolean = attemptRead { if (model == SteamModel.First) readFirst(report) else readSecond(report) }

    private inline fun attemptRead(read: () -> Boolean): Boolean = try {
        read()
    } catch (_: IndexOutOfBoundsException) {
        false // a report that was cut short
    }

    private fun readSecond(report: ByteArray): Boolean {
        val pads = when (report[0].toInt() and 0xff) {
            0x42, 0x45 -> 18
            0x47 -> 20 // a time stamp comes before the touchpads
            0x43 -> {
                battery = (report[2].toInt() and 0xff) to (report[1].toInt() == 2 || report[1].toInt() == 4)
                return false
            }
            else -> return false
        }
        if (report.size < pads + 12) return false
        buttons = (0..3).fold(0L) { all, at -> all or ((report[2 + at].toLong() and 0xff) shl (8 * at)) }
        axes[MotionEvent.AXIS_LTRIGGER] = report.share(6).coerceAtLeast(0f)
        axes[MotionEvent.AXIS_RTRIGGER] = report.share(8).coerceAtLeast(0f)
        place(MotionEvent.AXIS_X, MotionEvent.AXIS_Y, report.share(10), report.share(12))
        place(MotionEvent.AXIS_Z, MotionEvent.AXIS_RZ, report.share(14), report.share(16))
        pad(LEFT_PAD, buttons and 0x02000000 != 0L, report.share(pads), report.share(pads + 2), 0f)
        pad(RIGHT_PAD, buttons and 0x00200000 != 0L, report.share(pads + 6), report.share(pads + 8), 0f)
        cross(up = 0x2000, down = 0x400, left = 0x1000, right = 0x800)
        return true
    }

    private fun readFirst(report: ByteArray): Boolean {
        if (report[0].toInt() == 1 && report[1].toInt() == 0) {
            // 1 is what comes over the cable and the receiver, 7 what older firmware sends over Bluetooth.
            if (report[2].toInt() != 1 && report[2].toInt() != 7) return false
            buttons = keys(report, 8, 0..2)
            axes[MotionEvent.AXIS_LTRIGGER] = pull(report[11])
            axes[MotionEvent.AXIS_RTRIGGER] = pull(report[12])
            left(report.share(16), report.share(18))
            pad(RIGHT_PAD, buttons and 0x100000 != 0L, report.share(20), report.share(22), TURN)
        } else {
            if (report[0].toInt() and 0x0f != 4) return false
            readPieces(report)
        }
        cross(up = 0x100, down = 0x800, left = 0x400, right = 0x200)
        return true
    }

    /** Newer Bluetooth firmware sends only what changed, and says first which parts those are. */
    private fun readPieces(report: ByteArray) {
        val parts = (report[0].toInt() and 0xf0) or ((report[1].toInt() and 0xff) shl 8)
        var at = 2
        if (parts and 0x10 != 0) {
            buttons = keys(report, at, 0..2)
            at += 3
        }
        if (parts and 0x20 != 0) {
            axes[MotionEvent.AXIS_LTRIGGER] = pull(report[at])
            axes[MotionEvent.AXIS_RTRIGGER] = pull(report[at + 1])
            at += 2
        }
        if (parts and 0x40 != 0) at += 3
        if (parts and 0x80 != 0) {
            place(MotionEvent.AXIS_X, MotionEvent.AXIS_Y, report.share(at), report.share(at + 2))
            at += 4
        }
        if (parts and 0x100 != 0) {
            pad(LEFT_PAD, buttons and FINGER_LEFT != 0L, report.share(at), report.share(at + 2), -TURN)
            at += 4
        }
        if (parts and 0x200 != 0) pad(RIGHT_PAD, buttons and 0x100000 != 0L, report.share(at), report.share(at + 2), TURN)
    }

    /** The left touchpad and the stick share the same place in the report; two bits tell which of them it is. */
    private fun left(x: Float, y: Float) {
        val both = buttons and 0x800000 != 0L
        if (buttons and FINGER_LEFT != 0L) {
            pad(LEFT_PAD, true, x, y, -TURN)
            if (!both) place(MotionEvent.AXIS_X, MotionEvent.AXIS_Y, 0f, 0f)
        } else {
            place(MotionEvent.AXIS_X, MotionEvent.AXIS_Y, x, y)
            if (!both) {
                pad(LEFT_PAD, false, 0f, 0f, 0f)
                // A press of the stick is sent as a press of the touchpad that nobody touches.
                if (buttons and CLICK_LEFT != 0L) buttons = buttons and CLICK_LEFT.inv() or CLICK_STICK
            }
        }
    }

    private fun keys(report: ByteArray, at: Int, bytes: IntRange) = bytes.fold(0L) { all, byte -> all or ((report[at + byte].toLong() and 0xff) shl (8 * byte)) }

    private fun place(horizontal: Int, vertical: Int, x: Float, y: Float) {
        axes[horizontal] = x
        axes[vertical] = if (y == 0f) 0f else -y // Valve counts upwards, Android downwards
    }

    private fun pad(pad: Pair<Int, Int>, touched: Boolean, x: Float, y: Float, turn: Float) {
        if (!touched) return place(pad.first, pad.second, 0f, 0f)
        place(pad.first, pad.second, (cos(turn) * x - sin(turn) * y).coerceIn(-1f, 1f), (sin(turn) * x + cos(turn) * y).coerceIn(-1f, 1f))
    }

    private fun cross(up: Long, down: Long, left: Long, right: Long) {
        fun side(less: Long, more: Long) = (if (buttons and more != 0L) 1f else 0f) - (if (buttons and less != 0L) 1f else 0f)
        axes[MotionEvent.AXIS_HAT_X] = side(left, right)
        axes[MotionEvent.AXIS_HAT_Y] = side(up, down)
    }

    private fun pull(value: Byte): Float = (value.toInt() and 0xff).let { (((it shl 7) or it) / 26000f).coerceAtMost(1f) }

    private fun ByteArray.share(at: Int): Float = (((this[at].toInt() and 0xff) or (this[at + 1].toInt() shl 8)) / 32767f).coerceIn(-1f, 1f)

    private var expected = 0
    private val pieces = ByteArray(PIECE * 8)

    /** Takes one piece as sent over Bluetooth by the first model: a byte that counts, then 18 of the report. */
    fun segment(piece: ByteArray): ByteArray? {
        if (piece.size != PIECE + 1) return null
        val header = piece[0].toInt() and 0xff
        val number = header and 7
        if (header and 0x80 == 0) return null
        if (number != expected) {
            expected = 0
            if (number != 0) return null
        }
        piece.copyInto(pieces, number * PIECE, 1)
        if (header and 0x40 == 0) {
            expected = number + 1
            return null
        }
        expected = 0
        return pieces.copyOf((number + 1) * PIECE)
    }

    companion object {
        val LEFT_PAD = MotionEvent.AXIS_GENERIC_1 to MotionEvent.AXIS_GENERIC_2
        val RIGHT_PAD = MotionEvent.AXIS_GENERIC_3 to MotionEvent.AXIS_GENERIC_4
        const val PIECE = 18

        private const val TURN = 0.261799f // the touchpads of the first model are mounted 15 degrees askew
        private const val FINGER_LEFT = 0x080000L
        private const val CLICK_LEFT = 0x020000L
        private const val CLICK_STICK = 0x400000L

        private val first = listOf(
            0x80L to KeyEvent.KEYCODE_BUTTON_A,
            0x20L to KeyEvent.KEYCODE_BUTTON_B,
            0x40L to KeyEvent.KEYCODE_BUTTON_X,
            0x10L to KeyEvent.KEYCODE_BUTTON_Y,
            0x08L to KeyEvent.KEYCODE_BUTTON_L1,
            0x04L to KeyEvent.KEYCODE_BUTTON_R1,
            0x02L to KeyEvent.KEYCODE_BUTTON_L2,
            0x01L to KeyEvent.KEYCODE_BUTTON_R2,
            0x1000L to Keys.ARROW_LEFT,
            0x2000L to Keys.STEAM,
            0x4000L to Keys.ARROW_RIGHT,
            0x8000L to Keys.GRIP_LEFT,
            0x10000L to Keys.GRIP_RIGHT,
            CLICK_LEFT to Keys.PAD_LEFT,
            0x040000L to Keys.PAD_RIGHT,
            CLICK_STICK to KeyEvent.KEYCODE_BUTTON_THUMBL,
        )

        private val second = listOf(
            0x01L to KeyEvent.KEYCODE_BUTTON_A,
            0x02L to KeyEvent.KEYCODE_BUTTON_B,
            0x04L to KeyEvent.KEYCODE_BUTTON_X,
            0x08L to KeyEvent.KEYCODE_BUTTON_Y,
            0x10L to Keys.QUICK,
            0x20L to KeyEvent.KEYCODE_BUTTON_THUMBR,
            0x40L to Keys.MENU,
            0x80L to Keys.R4,
            0x100L to Keys.R5,
            0x200L to KeyEvent.KEYCODE_BUTTON_R1,
            0x4000L to Keys.VIEW,
            0x8000L to KeyEvent.KEYCODE_BUTTON_THUMBL,
            0x10000L to Keys.STEAM,
            0x20000L to Keys.L4,
            0x40000L to Keys.L5,
            0x80000L to KeyEvent.KEYCODE_BUTTON_L1,
            0x400000L to Keys.PAD_RIGHT,
            0x800000L to KeyEvent.KEYCODE_BUTTON_R2,
            0x4000000L to Keys.PAD_LEFT,
            0x8000000L to KeyEvent.KEYCODE_BUTTON_L2,
        )
    }
}

/** What is written to a Steam Controller. All of it is forgotten when the controller is switched off. */
object SteamOrders {
    private const val SETTINGS = 0x87
    private const val NO_PAD_MODE = 7

    /** Stops the controller from acting as a mouse and a keyboard, so that it tells about each part instead. */
    fun begin(model: SteamModel): List<ByteArray> = when (model) {
        SteamModel.First -> listOf(
            bytes(0x81), // no keys of a keyboard on the buttons
            // No mouse on either touchpad, and the whole report also through the receiver.
            bytes(SETTINGS, 9, 7, NO_PAD_MODE, 0, 8, NO_PAD_MODE, 0, 0x31, 2, 0),
        )
        SteamModel.Second -> listOf(bytes(SETTINGS, 3, 9, 0, 0))
    }

    /** Back to a mouse and a keyboard, as it was found. */
    fun end(model: SteamModel): List<ByteArray> = when (model) {
        SteamModel.First -> listOf(bytes(0x85), bytes(0x8e), bytes(SETTINGS, 3, 8, 0, 0))
        SteamModel.Second -> listOf(bytes(SETTINGS, 3, 9, 1, 0))
    }

    /** The first model has no motor: its touchpads tick, and 120 ticks a second feel like one. */
    fun tick(right: Boolean): ByteArray = bytes(0x8f, 8, if (right) 0 else 1, 0xa0, 0x0f, 0xa0, 0x0f, 60, 0, 0)

    /** The vibration of the second model, report number first. It stops by itself after 50 ms. */
    fun rumble(strength: Int): ByteArray = bytes(0x80, 0, 0, 0, strength and 0xff, strength shr 8, 0, strength and 0xff, strength shr 8, 0)

    /** The orders for the first model travel over Bluetooth in pieces, each with a byte that counts them. */
    fun pieces(order: ByteArray): List<ByteArray> {
        val parts = order.toList().chunked(SteamReader.PIECE)
        return parts.mapIndexed { index, part ->
            ByteArray(SteamReader.PIECE + 1).also {
                it[0] = (0x80 or index or (if (index == parts.lastIndex) 0x40 else 0)).toByte()
                part.toByteArray().copyInto(it, 1)
            }
        }
    }

    private fun bytes(vararg values: Int) = ByteArray(values.size) { values[it].toByte() }
}
