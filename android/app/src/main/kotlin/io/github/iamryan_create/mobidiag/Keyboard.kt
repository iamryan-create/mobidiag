package io.github.iamryan_create.mobidiag

import android.content.Context
import android.view.InputDevice
import android.view.KeyEvent
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import io.github.iamryan_create.mobidiag.probe.Attached
import java.util.Locale

/** Which keys have answered so far, and how. No order is kept, so nothing tells what was typed. */
class KeyTest {
    val pressed = mutableStateListOf<Int>()
    val tried = mutableStateListOf<Int>()

    /** Keys that this keyboard does not have, says the user. */
    val absent = mutableStateListOf<Int>()

    /** How often each key came down twice for one press. */
    val bounced = mutableStateMapOf<Int, Int>()

    /** The most keys that were down at once. */
    var most by mutableIntStateOf(0)
    private val released = mutableMapOf<Int, Long>()

    fun press(code: Int, time: Long) {
        if (code in pressed) return
        if (released[code]?.let { time - it in 0 until BOUNCE } == true) bounced[code] = (bounced[code] ?: 0) + 1
        pressed += code
        answered(code)
        absent -= code
        most = maxOf(most, pressed.size)
    }

    fun release(code: Int, time: Long) {
        answered(code)
        absent -= code
        pressed -= code
        // Only what was let go just now is needed. Longer times would tell the order of the keys.
        released.values.removeAll { time - it !in 0 until BOUNCE }
        released[code] = time
    }

    /** In the order of the numbers, for the same reason. */
    private fun answered(code: Int) {
        val place = tried.binarySearch(code)
        if (place < 0) tried.add(-place - 1, code)
    }

    /** The app is no longer in front: what is let go from now on will not be told. */
    fun letGo() {
        pressed.clear()
        released.clear()
    }

    fun toggle(code: Int) {
        if (code == Keymap.FN || code in tried) return
        if (code in absent) absent -= code else absent += code
    }

    fun missing(drawn: List<Keymap.Key>): List<Int> = drawn.map { it.code }.filter { it != Keymap.FN && it !in tried && it !in absent }

    companion object {
        /** A key that comes back after so few milliseconds did so by itself: no finger is that fast. */
        const val BOUNCE = 30L
    }
}

/** The keyboard under test. The activity hands the events over; what is typed elsewhere never comes here. */
object Keyboard {
    private var open = false
    var test by mutableStateOf(KeyTest())
        private set

    /** The one that was used last. Another one begins a test of its own. */
    var device by mutableStateOf<Int?>(null)
        private set

    fun start() {
        open = true
        startOver()
    }

    fun startOver() {
        test = KeyTest()
        device = null
    }

    fun stop() {
        open = false
        startOver()
    }

    fun letGo() = test.letGo()

    /** Whether the event was meant for the test. */
    fun key(event: KeyEvent): Boolean {
        if (!open || event.scanCode <= 0) return false
        val from = event.device ?: return false
        if (Attached.keyboards().none { it.vendorId == from.vendorId && it.productId == from.productId }) return false
        // Some keyboards are several devices at once: one for the letters, one for the volume.
        val same = device?.let(InputDevice::getDevice)?.let { it.vendorId == from.vendorId && it.productId == from.productId }
        take(event, fresh = same == false)
        if (same != true) device = event.deviceId
        return true
    }

    fun take(event: KeyEvent, fresh: Boolean = false) {
        if (fresh) test = KeyTest()
        when {
            event.repeatCount > 0 -> Unit
            event.action == KeyEvent.ACTION_DOWN -> test.press(event.scanCode, event.eventTime)
            event.action == KeyEvent.ACTION_UP -> test.release(event.scanCode, event.eventTime)
        }
    }
}

/** How the keyboard looks, as the user said. */
class KeyboardLook(context: Context) {
    private val store = context.getSharedPreferences("keyboard", Context.MODE_PRIVATE)
    var language by mutableStateOf(
        Keymap.Language.entries.find { it.name == store.getString("language", null) } ?: Locale.getDefault().let { Keymap.Language.of(it.language, it.country) },
    )
        private set
    var size by mutableStateOf(Keymap.Size.entries.find { it.name == store.getString("size", null) } ?: Keymap.Size.Compact)
        private set

    fun choose(language: Keymap.Language = this.language, size: Keymap.Size = this.size) {
        this.language = language
        this.size = size
        store.edit().putString("language", language.name).putString("size", size.name).apply()
    }
}
