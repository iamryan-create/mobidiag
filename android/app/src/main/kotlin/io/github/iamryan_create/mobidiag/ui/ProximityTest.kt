package io.github.iamryan_create.mobidiag.ui

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.hardware.display.DisplayManager
import android.os.PowerManager
import android.view.Display
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import io.github.iamryan_create.mobidiag.R
import io.github.iamryan_create.mobidiag.attempt
import kotlinx.coroutines.delay

/** As Android judges it: most sensors only know two values, and 5 cm or more means far. */
internal fun isNear(distance: Float, reach: Float): Boolean = distance >= 0 && distance < minOf(reach, 5f)

private enum class Call { Idle, Waiting, Worked, Nothing }

private const val CALL_TIME = 20_000L

@Composable
internal fun proximityTest(): Boolean {
    val context = LocalContext.current
    val look = LocalLook.current
    val manager = remember { context.getSystemService(SensorManager::class.java) }
    // Phones can list more than one, and not all of them answer outside a call.
    val sensors = remember { listOf(true, false).mapNotNull { manager.getDefaultSensor(Sensor.TYPE_PROXIMITY, it) }.distinctBy { it.name } }
    if (sensors.isEmpty()) return missing("This phone lists no proximity sensor.")
    val near = remember { mutableStateMapOf<String, Boolean>() }
    val reacted = remember { mutableStateListOf<String>() }
    DisposableEffect(Unit) {
        val listener = object : SensorEventListener {
            override fun onSensorChanged(event: SensorEvent) {
                val name = event.sensor.name
                val now = isNear(event.values[0], event.sensor.maximumRange)
                if (near[name] == !now && name !in reacted) reacted += name
                near[name] = now
            }

            override fun onAccuracyChanged(sensor: Sensor, accuracy: Int) = Unit
        }
        sensors.forEach { manager.registerListener(listener, it, SensorManager.SENSOR_DELAY_FASTEST) }
        onDispose { manager.unregisterListener(listener) }
    }

    Say("It turns the display off when you hold the phone to your ear. It sits at the top edge, by the earpiece: rest your palm there for a second, then take it away.")
    sensors.forEach { sensor ->
        Pane {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(near[sensor.name]?.let { if (it) "Near" else "Far" } ?: "Waiting…", style = MaterialTheme.typography.titleLarge, color = look.ink)
                    Text("${sensor.name}, ${sensor.vendor}", style = MaterialTheme.typography.bodySmall, color = look.ink2)
                }
                if (sensor.name in reacted) Glyph(R.drawable.ic_circle_check, look.good, description = "It reacts")
            }
        }
    }
    InCall()
    return true
}

/** Lets Android use the sensor by itself, as the phone app does. */
@Composable
private fun InCall() {
    val context = LocalContext.current
    val power = remember { context.getSystemService(PowerManager::class.java) }
    if (!power.isWakeLockLevelSupported(PowerManager.PROXIMITY_SCREEN_OFF_WAKE_LOCK)) return
    val look = LocalLook.current
    var call by remember { mutableStateOf(Call.Idle) }
    val lock = remember { power.newWakeLock(PowerManager.PROXIMITY_SCREEN_OFF_WAKE_LOCK, "mobidiag:proximity") }
    DisposableEffect(Unit) { onDispose { attempt { if (lock.isHeld) lock.release() } } }
    LaunchedEffect(call) {
        if (call != Call.Waiting) return@LaunchedEffect
        val display = context.getSystemService(DisplayManager::class.java).getDisplay(Display.DEFAULT_DISPLAY)
        // The limit is there in any case, so the display cannot stay dark.
        lock.acquire(CALL_TIME)
        var left = CALL_TIME
        while (left > 0 && display.state != Display.STATE_OFF) {
            delay(100)
            left -= 100
        }
        val worked = display.state == Display.STATE_OFF
        // Until the hand is gone: letting go now would light the display under it.
        while (left > 0 && display.state == Display.STATE_OFF) {
            delay(100)
            left -= 100
        }
        attempt { if (lock.isHeld) lock.release() }
        call = if (worked) Call.Worked else Call.Nothing
    }
    Pane(title = "As in a call") {
        Text(
            when (call) {
                Call.Idle -> "For 20 seconds Android turns the display off while the sensor is covered. Some phones only use it this way."
                Call.Waiting -> "Cover the top edge now, or hold the phone to your ear. The display has to go dark, then come back."
                Call.Worked -> "The display went dark: the sensor works."
                Call.Nothing -> "The display stayed on. Some phones use the sensor only in real calls: make one, for example to your voicemail, and hold the phone to your ear. If the display stays on there too, the sensor has a problem."
            },
            style = MaterialTheme.typography.bodyMedium,
            color = if (call == Call.Worked) look.good else look.ink2,
        )
        Pill(if (call == Call.Waiting) "Waiting…" else "Start", Modifier.fillMaxWidth().padding(top = 12.dp), enabled = call != Call.Waiting) { call = Call.Waiting }
    }
}
