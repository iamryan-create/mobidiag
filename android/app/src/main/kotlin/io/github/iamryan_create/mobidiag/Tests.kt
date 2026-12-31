package io.github.iamryan_create.mobidiag

import android.content.Context
import androidx.compose.runtime.mutableStateMapOf

enum class Test(val title: String, val hint: String, val icon: Int, val whole: Boolean = false) {
    Touch("Touch", "Colour every square, also with several fingers", R.drawable.ic_pointer, whole = true),
    Colours("Display", "Look for dead pixels, stains and burn-in", R.drawable.ic_palette, whole = true),
    Speakers("Speakers", "A tone from each side", R.drawable.ic_speaker),
    Microphone("Microphone", "Speak and watch the level", R.drawable.ic_mic),
    Vibration("Vibration", "Three pulses, from soft to strong", R.drawable.ic_vibrate),
    Buttons("Buttons", "Volume up and volume down", R.drawable.ic_toggle_left),
    Sensors("Sensors", "Tilt and turn the phone, and light it", R.drawable.ic_radar),
    Torch("Flash", "Turn the light on and off", R.drawable.ic_flashlight),
    Controller("Controller", "Sticks, triggers, buttons and drift", R.drawable.ic_gamepad_2),
    Keyboard("Keyboard", "Every key, double presses, keys held together", R.drawable.ic_keyboard),
}

/** What the user answered, kept until they do the test again. */
class Results(context: Context) {
    private val store = context.getSharedPreferences("results", Context.MODE_PRIVATE)
    val all = mutableStateMapOf<Test, Boolean>()

    init {
        Test.entries.forEach { if (store.contains(it.name)) all[it] = store.getBoolean(it.name, false) }
    }

    fun set(test: Test, passed: Boolean) {
        all[test] = passed
        store.edit().putBoolean(test.name, passed).apply()
    }

    fun clear() {
        all.clear()
        store.edit().clear().apply()
    }
}
