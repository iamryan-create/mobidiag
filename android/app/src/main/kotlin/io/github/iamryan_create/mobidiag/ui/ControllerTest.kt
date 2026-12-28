package io.github.iamryan_create.mobidiag.ui

import android.Manifest
import android.content.Context
import android.hardware.usb.UsbDevice
import android.hardware.usb.UsbManager
import android.os.Build
import android.os.VibrationEffect
import android.view.InputDevice
import android.view.MotionEvent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import io.github.iamryan_create.mobidiag.Drift
import io.github.iamryan_create.mobidiag.Pad
import io.github.iamryan_create.mobidiag.R
import io.github.iamryan_create.mobidiag.attempt
import io.github.iamryan_create.mobidiag.probe.Attached
import io.github.iamryan_create.mobidiag.short
import io.github.iamryan_create.mobidiag.steam.SteamBluetooth
import io.github.iamryan_create.mobidiag.steam.SteamLink
import io.github.iamryan_create.mobidiag.steam.SteamModel
import io.github.iamryan_create.mobidiag.steam.SteamReader
import io.github.iamryan_create.mobidiag.steam.SteamUsb
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlin.math.roundToInt

/** How far the app is in reading a Steam Controller by itself. */
sealed interface Steam {
    data object None : Steam
    class Ask(val device: UsbDevice) : Steam
    class Opening(val model: SteamModel, val wireless: Boolean) : Steam
    class Refused(val model: SteamModel) : Steam
    class Away(val model: SteamModel) : Steam
    class Ready(val link: SteamLink) : Steam
}

@Composable
internal fun controllerTest(): Boolean {
    DisposableEffect(Unit) {
        Pad.start(controller = true)
        onDispose { Pad.stop() }
    }
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val found = live(1500) { Attached.controllers() }.orEmpty()
    val steam = steam(context)
    if (steam is Steam.Ready) {
        val link = steam.link
        val pad = remember(link) { steamPad(link) { scope.launch { attempt { link.vibrate() } } } }
        if (Pad.axes.isEmpty()) {
            Say(if (link.wireless) "${link.model.title} found. Press its Steam button to wake it, then move a stick." else "${link.model.title} found. Press a button or move a stick.")
        }
        ControllerPanes(pad)
        return true
    }
    val device = Pad.device?.let(InputDevice::getDevice) ?: found.firstOrNull()
    if (device != null) {
        val pad = remember(device.id) {
            Gamepad(
                name = device.name,
                vendor = device.vendorId,
                right = rightStick(device),
                triggers = triggers.filter { (_, axes) -> axes.any { device.getMotionRange(it) != null } },
                rumble = { rumble(device) },
            )
        }
        ControllerPanes(pad)
        return true
    }
    SteamSteps(steam)
    return false
}

/** What to do until a controller can be tested. */
@Composable
fun SteamSteps(steam: Steam) {
    val context = LocalContext.current
    var allowed by remember { mutableStateOf(SteamBluetooth.allowed(context)) }
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { allowed = it }
    when (steam) {
        is Steam.Ask -> {
            Say("A Steam Controller is on the cable. Android sees only a mouse and a keyboard in it, so this app reads it directly. Android asks you first.")
            Pill("Allow the Steam Controller", Modifier.fillMaxWidth(), R.drawable.ic_usb, strong = true) {
                attempt { SteamUsb.ask(context, context.getSystemService(UsbManager::class.java), steam.device) }
            }
        }
        is Steam.Opening -> Say("Connecting to ${steam.model.title}${if (steam.wireless) " over Bluetooth" else ""}…")
        is Steam.Refused -> Say("${steam.model.title} is connected but did not let itself be read. Close other apps that use it, such as Steam Link, then plug it in again.")
        is Steam.Away -> Say("${steam.model.title} is paired but does not answer. Switch it on with its Steam button. If it is connected to a computer, switch that connection off, or use a cable.")
        else -> {
            Say("Connect a controller by USB or Bluetooth, then press one of its buttons.")
            Pane(title = "Nothing happens?", icon = R.drawable.ic_plug) {
                Text(
                    "By cable, some phones want OTG switched on in their settings, and the cable has to carry data. Over Bluetooth, pair the controller in Android's settings first.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = LocalLook.current.ink2,
                )
            }
            if (!allowed) Pane(title = "Steam Controller over Bluetooth", icon = R.drawable.ic_gamepad_2) {
                Text(
                    "Android takes it for a mouse. Let the app use nearby devices and it reads the controller directly. By cable this is not needed.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = LocalLook.current.ink2,
                )
                Pill("Allow nearby devices", Modifier.fillMaxWidth().padding(top = 12.dp), strong = true) { ask.launch(Manifest.permission.BLUETOOTH_CONNECT) }
            }
        }
    }
}

/** Looks for a Steam Controller, on the cable first, and reads it for as long as the test is open. */
@Composable
private fun steam(context: Context): Steam {
    val state by produceState<Steam>(Steam.None) {
        val usb = context.getSystemService(UsbManager::class.java)

        suspend fun follow(link: SteamLink, watch: () -> Unit) {
            try {
                value = Steam.Ready(link)
                coroutineScope {
                    val hold = launch { link.hold() }
                    var round = 0
                    while (!link.lost) {
                        link.news()?.let(Pad::steam)
                        if (round++ % 60 == 0) watch()
                        delay(16)
                    }
                    hold.cancel()
                }
            } finally {
                withContext(NonCancellable) { attempt { link.close() } }
                Pad.start(controller = true)
                value = Steam.None
            }
        }

        while (true) {
            val device = SteamUsb.find(usb)
            val model = device?.let { SteamModel.of(it.vendorId, it.productId) }
            if (device != null && model != null) {
                if (!usb.hasPermission(device)) {
                    value = Steam.Ask(device)
                } else {
                    value = Steam.Opening(model, wireless = false)
                    val link = withContext(Dispatchers.IO) { SteamUsb.open(usb, device) }
                    if (link != null) {
                        follow(link) { link.gone(usb, device) }
                    } else {
                        value = Steam.Refused(model)
                        delay(3000)
                    }
                }
            } else if (Attached.controllers().isEmpty()) {
                val paired = SteamBluetooth.find(context)
                if (paired.isEmpty()) value = Steam.None
                for (one in paired) {
                    val kind = SteamBluetooth.model(one) ?: continue
                    if (value !is Steam.Away) value = Steam.Opening(kind, wireless = true)
                    val link = attempt { SteamBluetooth.open(context, one) }
                    if (link != null) follow(link) {} else value = Steam.Away(kind)
                }
            } else {
                value = Steam.None
            }
            delay(700)
        }
    }
    return state
}

fun steamPad(link: SteamLink, rumble: () -> Unit) = steamPad(link.model, rumble)

fun steamPad(model: SteamModel, rumble: () -> Unit) = Gamepad(
    name = model.title,
    vendor = SteamModel.VALVE,
    right = (MotionEvent.AXIS_Z to MotionEvent.AXIS_RZ).takeIf { model == SteamModel.Second },
    triggers = listOf("Left trigger" to listOf(MotionEvent.AXIS_LTRIGGER), "Right trigger" to listOf(MotionEvent.AXIS_RTRIGGER)),
    pads = listOf("Left touchpad" to SteamReader.LEFT_PAD, "Right touchpad" to SteamReader.RIGHT_PAD),
    rumble = rumble,
)

private val triggers = listOf("Left trigger" to listOf(MotionEvent.AXIS_LTRIGGER, MotionEvent.AXIS_BRAKE), "Right trigger" to listOf(MotionEvent.AXIS_RTRIGGER, MotionEvent.AXIS_GAS))

class Gamepad(
    val name: String,
    val vendor: Int,
    val right: Pair<Int, Int>?,
    val triggers: List<Pair<String, List<Int>>>,
    val pads: List<Pair<String, Pair<Int, Int>>> = emptyList(),
    val rumble: () -> Unit,
)

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ControllerPanes(pad: Gamepad) {
    val look = LocalLook.current
    val sticks = listOfNotNull(
        "Left stick" to (MotionEvent.AXIS_X to MotionEvent.AXIS_Y),
        pad.right?.let { "Right stick" to it },
    )
    val drift = remember(pad) { mutableStateMapOf<String, Drift>() }
    var measuring by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    Pane(title = pad.name, icon = R.drawable.ic_gamepad_2) {
        Pad.battery?.let { (charge, charging) ->
            Text("Battery $charge%" + if (charging) ", charging" else "", style = MaterialTheme.typography.bodyMedium, color = look.ink2, modifier = Modifier.padding(bottom = 8.dp))
        }
        Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(16.dp, Alignment.CenterHorizontally)) {
            sticks.forEach { (name, axes) -> Place(name, axes, Modifier.weight(1f, fill = false).widthIn(max = 220.dp), drift[name]) }
        }
        Pill(
            if (measuring) "Do not touch the sticks…" else "Measure the drift",
            Modifier.fillMaxWidth().padding(top = 14.dp),
            enabled = !measuring && Pad.axes.isNotEmpty(),
        ) {
            measuring = true
            scope.launch {
                delay(700)
                val samples = sticks.associate { it.first to mutableListOf<Pair<Float, Float>>() }
                repeat(40) {
                    sticks.forEach { (name, axes) -> samples.getValue(name) += (Pad.axes[axes.first] ?: 0f) to (Pad.axes[axes.second] ?: 0f) }
                    delay(50)
                }
                samples.forEach { (name, all) -> Drift.of(all)?.let { drift[name] = it } }
                measuring = false
            }
        }
        val what = if (sticks.size > 1) "both sticks" else "the stick"
        Text(
            if (Pad.axes.isEmpty()) "Move $what around first." else "Move $what, let go, then measure.",
            style = MaterialTheme.typography.bodySmall,
            color = look.ink3,
            modifier = Modifier.padding(top = 8.dp),
        )
    }
    if (pad.pads.isNotEmpty()) {
        Pane(title = "Touchpads") {
            Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                pad.pads.forEach { (name, axes) -> Place(name, axes, Modifier.weight(1f)) }
            }
        }
    }
    if (pad.triggers.isNotEmpty()) {
        Pane(title = "Triggers") {
            pad.triggers.forEach { (name, axes) ->
                val value = axes.maxOf { Pad.axes[it] ?: 0f }
                Row(Modifier.padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(name, style = MaterialTheme.typography.bodyMedium, color = look.ink2, modifier = Modifier.weight(0.4f))
                    Meter(value, Modifier.weight(0.42f))
                    Text("${(value * 100).roundToInt()}%", style = MaterialTheme.typography.bodyMedium, color = look.ink, textAlign = TextAlign.End, modifier = Modifier.weight(0.18f))
                }
            }
        }
    }
    Pane(title = "Buttons") {
        if (Pad.seen.isEmpty()) Say("Press them all, one by one.")
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Pad.seen.forEach { Lamp(Pad.name(it, pad.vendor), it in Pad.pressed, true) }
        }
        cross().takeIf { it.isNotEmpty() }?.let { Text("Directional pad: $it", style = MaterialTheme.typography.bodyMedium, color = look.ink, modifier = Modifier.padding(top = 8.dp)) }
    }
    Pill("Vibrate", Modifier.fillMaxWidth(), R.drawable.ic_vibrate, onClick = pad.rumble)
}

/** Where a stick, or a finger on a touchpad, is now. */
@Composable
private fun Place(name: String, axes: Pair<Int, Int>, modifier: Modifier, drift: Drift? = null) {
    val look = LocalLook.current
    val x = Pad.axes[axes.first] ?: 0f
    val y = Pad.axes[axes.second] ?: 0f
    Column(modifier, horizontalAlignment = Alignment.CenterHorizontally) {
        Canvas(Modifier.fillMaxWidth().aspectRatio(1f).padding(6.dp)) {
            val reach = size.minDimension / 2 - 8.dp.toPx()
            drawCircle(look.line, reach)
            drawCircle(look.ink3, reach, style = Stroke(1.dp.toPx()))
            drawLine(look.line, center.copy(x = center.x - reach), center.copy(x = center.x + reach), 1.dp.toPx())
            drawLine(look.line, center.copy(y = center.y - reach), center.copy(y = center.y + reach), 1.dp.toPx())
            drawCircle(look.accent, 8.dp.toPx(), center + Offset(x, y) * reach)
        }
        Text(name, style = MaterialTheme.typography.bodySmall, color = look.ink2)
        Text("${(x * 100).roundToInt()}, ${(y * 100).roundToInt()}", style = MaterialTheme.typography.bodyMedium, color = look.ink)
        if (drift != null) {
            Text("${drift.percent.short()}% at rest", style = MaterialTheme.typography.bodyMedium, color = look.of(drift.level), textAlign = TextAlign.Center)
            Text(drift.meaning, style = MaterialTheme.typography.bodySmall, color = look.ink2, textAlign = TextAlign.Center)
        }
    }
}

/** Most controllers use Z and RZ, a few RX and RY. */
private fun rightStick(device: InputDevice): Pair<Int, Int>? = listOf(MotionEvent.AXIS_Z to MotionEvent.AXIS_RZ, MotionEvent.AXIS_RX to MotionEvent.AXIS_RY)
    .firstOrNull { device.getMotionRange(it.first) != null && device.getMotionRange(it.second) != null }

private fun cross(): String {
    val x = Pad.axes[MotionEvent.AXIS_HAT_X] ?: 0f
    val y = Pad.axes[MotionEvent.AXIS_HAT_Y] ?: 0f
    return listOfNotNull("up".takeIf { y < -0.5f }, "down".takeIf { y > 0.5f }, "left".takeIf { x < -0.5f }, "right".takeIf { x > 0.5f }).joinToString(" and ")
}

@Suppress("DEPRECATION")
private fun rumble(device: InputDevice) {
    val effect = VibrationEffect.createOneShot(500, 255)
    attempt { if (Build.VERSION.SDK_INT >= 31) device.vibratorManager.defaultVibrator.vibrate(effect) else device.vibrator.vibrate(effect) }
}
