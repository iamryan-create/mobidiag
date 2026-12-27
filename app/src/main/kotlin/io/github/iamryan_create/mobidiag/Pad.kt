package io.github.iamryan_create.mobidiag

import android.view.InputDevice
import android.view.KeyEvent
import android.view.MotionEvent
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlin.math.hypot

/** What the hardware buttons and controllers do while a test is open. The activity hands the events over. */
object Pad {
    /** Whether a test wants the volume buttons, or a controller's, instead of the system. */
    var volume = false
    var controller = false

    val pressed = mutableStateListOf<Int>()
    val seen = mutableStateListOf<Int>()
    val axes = mutableStateMapOf<Int, Float>()
    var device by mutableStateOf<Int?>(null)

    fun start(volume: Boolean = false, controller: Boolean = false) {
        this.volume = volume
        this.controller = controller
        pressed.clear()
        seen.clear()
        axes.clear()
        device = null
    }

    fun stop() = start()

    /** Whether the event was meant for a test. */
    fun key(event: KeyEvent): Boolean {
        val ours = (volume && event.keyCode in volumes) || (controller && fromController(event.device, event.source))
        if (!ours) return false
        if (controller) device = event.deviceId
        if (event.action == KeyEvent.ACTION_DOWN) {
            if (event.keyCode !in pressed) pressed += event.keyCode
            if (event.keyCode !in seen) seen += event.keyCode
        } else {
            pressed -= event.keyCode
        }
        return true
    }

    fun motion(event: MotionEvent): Boolean {
        if (!controller || !event.isFromSource(InputDevice.SOURCE_JOYSTICK)) return false
        device = event.deviceId
        event.device?.motionRanges?.forEach { axes[it.axis] = event.getAxisValue(it.axis) }
        return true
    }

    private fun fromController(device: InputDevice?, source: Int) =
        source and InputDevice.SOURCE_GAMEPAD == InputDevice.SOURCE_GAMEPAD ||
            source and InputDevice.SOURCE_JOYSTICK == InputDevice.SOURCE_JOYSTICK ||
            device?.supportsSource(InputDevice.SOURCE_GAMEPAD) == true

    private val volumes = setOf(KeyEvent.KEYCODE_VOLUME_UP, KeyEvent.KEYCODE_VOLUME_DOWN)

    private const val SONY = 0x054c

    fun name(key: Int, vendor: Int): String {
        if (vendor == SONY) {
            when (key) {
                KeyEvent.KEYCODE_BUTTON_A -> return "Cross"
                KeyEvent.KEYCODE_BUTTON_B -> return "Circle"
                KeyEvent.KEYCODE_BUTTON_X -> return "Square"
                KeyEvent.KEYCODE_BUTTON_Y -> return "Triangle"
            }
        }
        return names[key] ?: KeyEvent.keyCodeToString(key).removePrefix("KEYCODE_").replace('_', ' ').lowercase().replaceFirstChar(Char::uppercase)
    }

    private val names = mapOf(
        KeyEvent.KEYCODE_BUTTON_A to "A",
        KeyEvent.KEYCODE_BUTTON_B to "B",
        KeyEvent.KEYCODE_BUTTON_C to "C",
        KeyEvent.KEYCODE_BUTTON_X to "X",
        KeyEvent.KEYCODE_BUTTON_Y to "Y",
        KeyEvent.KEYCODE_BUTTON_Z to "Z",
        KeyEvent.KEYCODE_BUTTON_L1 to "L1",
        KeyEvent.KEYCODE_BUTTON_R1 to "R1",
        KeyEvent.KEYCODE_BUTTON_L2 to "L2",
        KeyEvent.KEYCODE_BUTTON_R2 to "R2",
        KeyEvent.KEYCODE_BUTTON_THUMBL to "Left stick",
        KeyEvent.KEYCODE_BUTTON_THUMBR to "Right stick",
        KeyEvent.KEYCODE_BUTTON_START to "Start",
        KeyEvent.KEYCODE_BUTTON_SELECT to "Select",
        KeyEvent.KEYCODE_BUTTON_MODE to "Home",
        KeyEvent.KEYCODE_BACK to "Back",
    )
}

/** How far from its centre a stick stays by itself, in percent, and what that means. */
data class Drift(val percent: Float) {
    val level get() = if (percent < 5) Level.Good else if (percent < 12) Level.Warning else Level.Critical
    val meaning get() = when (level) {
        Level.Good -> "No drift worth noticing"
        Level.Warning -> "Slight drift: most games hide it"
        else -> "It drifts"
    }

    companion object {
        fun of(samples: List<Pair<Float, Float>>): Drift? {
            if (samples.isEmpty()) return null
            val x = samples.map { it.first }.average()
            val y = samples.map { it.second }.average()
            return Drift((hypot(x, y) * 100).toFloat())
        }
    }
}
