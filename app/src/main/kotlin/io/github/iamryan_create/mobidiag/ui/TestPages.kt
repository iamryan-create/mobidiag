package io.github.iamryan_create.mobidiag.ui

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Context
import android.content.pm.PackageManager
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.MediaRecorder
import android.os.Build
import android.os.VibrationAttributes
import android.os.VibrationEffect
import android.os.Vibrator
import android.view.InputDevice
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.WindowManager
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import io.github.iamryan_create.mobidiag.Drift
import io.github.iamryan_create.mobidiag.Pad
import io.github.iamryan_create.mobidiag.R
import io.github.iamryan_create.mobidiag.Results
import io.github.iamryan_create.mobidiag.Test
import io.github.iamryan_create.mobidiag.attempt
import io.github.iamryan_create.mobidiag.probe.Attached
import io.github.iamryan_create.mobidiag.short
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlin.math.PI
import kotlin.math.log10
import kotlin.math.max
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.math.sqrt

@Composable
fun TestPage(test: Test, results: Results, onClose: () -> Unit) {
    var asking by remember { mutableStateOf(false) }
    val answer: (Boolean) -> Unit = {
        results.set(test, it)
        onClose()
    }
    if (test.whole && !asking) {
        WholeScreen()
        if (test == Test.Touch) TouchTest { asking = true } else ColourTest { asking = true }
        return
    }
    val inset = WindowInsets.safeDrawing.asPaddingValues()
    var judge = true
    Column(Modifier.fillMaxSize().padding(inset), horizontalAlignment = Alignment.CenterHorizontally) {
        Row(Modifier.fillMaxWidth().padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
            RoundButton(R.drawable.ic_arrow_left, "Back", onClick = onClose)
            Text(test.title, style = MaterialTheme.typography.titleLarge, color = LocalLook.current.ink, modifier = Modifier.padding(start = 14.dp))
        }
        Column(
            Modifier.weight(1f).widthIn(max = 720.dp).fillMaxWidth().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            when (test) {
                Test.Touch -> Say("Did every square change colour?")
                Test.Colours -> Say("Were all five colours even, with no dots, stains or shadows?")
                Test.Speakers -> SpeakerTest()
                Test.Microphone -> MicrophoneTest()
                Test.Vibration -> judge = vibrationTest()
                Test.Buttons -> ButtonTest()
                Test.Sensors -> judge = sensorTest()
                Test.Proximity -> judge = proximityTest()
                Test.Torch -> judge = torchTest()
                Test.Controller -> judge = controllerTest()
            }
        }
        if (judge) Row(Modifier.padding(16.dp).widthIn(max = 720.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Pill("Has a problem", Modifier.weight(1f), R.drawable.ic_x) { answer(false) }
            Pill("Works", Modifier.weight(1f), R.drawable.ic_check, strong = true) { answer(true) }
        }
    }
}

@Composable
internal fun missing(text: String): Boolean {
    Say(text)
    return false
}

@Composable
internal fun Say(text: String) = Text(text, style = MaterialTheme.typography.bodyLarge, color = LocalLook.current.ink2)

/** Hides the bars and keeps the display on until the test is over. */
@Composable
private fun WholeScreen() {
    val view = LocalView.current
    DisposableEffect(Unit) {
        val window = (view.context as? Activity)?.window
        val bars = window?.let { WindowCompat.getInsetsController(it, view) }
        bars?.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
        bars?.hide(WindowInsetsCompat.Type.systemBars())
        window?.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        onDispose {
            bars?.show(WindowInsetsCompat.Type.systemBars())
            window?.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        }
    }
}

@Composable
private fun TouchTest(done: () -> Unit) {
    BackHandler(onBack = done)
    val look = LocalLook.current
    val touched = remember { mutableStateListOf<Int>() }
    val fingers = remember { mutableStateMapOf<Long, Offset>() }
    var most by remember { mutableIntStateOf(0) }
    val columns = 8
    var rows by remember { mutableIntStateOf(16) }
    LaunchedEffect(touched.size, rows) {
        if (touched.size >= columns * rows) {
            delay(500)
            done()
        }
    }
    Box(
        Modifier.fillMaxSize().semantics { contentDescription = "Grid of squares to touch" }.pointerInput(Unit) {
            rows = max(1, (size.height / (size.width / columns.toFloat())).roundToInt())
            awaitEachGesture {
                do {
                    val event = awaitPointerEvent()
                    event.changes.forEach { change ->
                        if (change.pressed) {
                            fingers[change.id.value] = change.position
                            // The points between two frames count too, or a quick swipe would leave gaps.
                            (change.historical.map { it.position } + change.position).forEach { at ->
                                val column = (at.x / size.width * columns).toInt().coerceIn(0, columns - 1)
                                val row = (at.y / size.height * rows).toInt().coerceIn(0, rows - 1)
                                val cell = row * columns + column
                                if (cell !in touched) touched += cell
                            }
                        } else {
                            fingers -= change.id.value
                        }
                        change.consume()
                    }
                    most = max(most, fingers.size)
                } while (event.changes.any { it.pressed })
                fingers.clear()
            }
        },
    ) {
        Canvas(Modifier.fillMaxSize()) {
            val cell = Size(size.width / columns, size.height / rows)
            for (index in 0 until columns * rows) {
                val corner = Offset(index % columns * cell.width, index / columns * cell.height)
                if (index in touched) drawRect(look.accent.copy(alpha = 0.55f), corner, cell)
                drawRect(look.line, corner, cell, style = Stroke(1.dp.toPx()))
            }
            fingers.values.forEach { drawCircle(look.ink, 34.dp.toPx(), it, style = Stroke(2.dp.toPx())) }
        }
        Column(Modifier.align(Alignment.Center), horizontalAlignment = Alignment.CenterHorizontally) {
            Text("${columns * rows - touched.size} squares left", style = MaterialTheme.typography.titleMedium, color = look.ink)
            Text("Most fingers at once: $most", style = MaterialTheme.typography.bodySmall, color = look.ink2)
            Text("Go back when some cannot be coloured", style = MaterialTheme.typography.bodySmall, color = look.ink2)
        }
    }
}

@Composable
private fun ColourTest(done: () -> Unit) {
    BackHandler(onBack = done)
    val colours = listOf("Red" to Color.Red, "Green" to Color.Green, "Blue" to Color.Blue, "White" to Color.White, "Black" to Color.Black)
    var index by remember { mutableIntStateOf(0) }
    var hint by remember { mutableStateOf(true) }
    LaunchedEffect(Unit) {
        delay(2500)
        hint = false
    }
    val (name, colour) = colours[index]
    Box(
        Modifier.fillMaxSize().background(colour).clickable(onClickLabel = "Next colour") { if (index < colours.lastIndex) index++ else done() }
            .semantics { contentDescription = name },
        contentAlignment = Alignment.Center,
    ) {
        if (hint) Text("Touch for the next colour", style = MaterialTheme.typography.titleMedium, color = Color.White)
    }
}

private enum class Side(val title: String) { Left("Left"), Both("Both"), Right("Right") }

@Composable
private fun SpeakerTest() {
    val scope = rememberCoroutineScope()
    var playing by remember { mutableStateOf<Side?>(null) }
    Say("Hold the phone sideways to tell left from right. On phones with one loudspeaker all three sound the same. Raise the volume first.")
    Side.entries.forEach { side ->
        Pill(if (playing == side) "Playing…" else side.title, Modifier.fillMaxWidth(), R.drawable.ic_volume_2, enabled = playing == null) {
            playing = side
            scope.launch {
                try {
                    play(side)
                } finally {
                    playing = null
                }
            }
        }
    }
}

/** A sweep from 200 Hz to 4 kHz: rattling and missing tones are easier to hear than in one note. */
private suspend fun play(side: Side) = withContext(Dispatchers.IO) {
    val rate = 48_000
    val frames = rate * 2
    val sound = ShortArray(frames * 2)
    var phase = 0.0
    for (frame in 0 until frames) {
        val part = frame / frames.toDouble()
        phase += 2 * PI * 200 * Math.pow(20.0, part) / rate
        val fade = minOf(1.0, part * 20, (1 - part) * 20)
        val value = (sin(phase) * fade * 0.5 * Short.MAX_VALUE).toInt().toShort()
        if (side != Side.Right) sound[frame * 2] = value
        if (side != Side.Left) sound[frame * 2 + 1] = value
    }
    val track = AudioTrack(
        AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build(),
        AudioFormat.Builder().setSampleRate(rate).setEncoding(AudioFormat.ENCODING_PCM_16BIT).setChannelMask(AudioFormat.CHANNEL_OUT_STEREO).build(),
        sound.size * 2,
        AudioTrack.MODE_STATIC,
        AudioManager.AUDIO_SESSION_ID_GENERATE,
    )
    try {
        track.write(sound, 0, sound.size)
        track.play()
        delay(2100)
    } finally {
        track.release()
    }
}

@Composable
private fun MicrophoneTest() {
    val context = LocalContext.current
    var allowed by remember { mutableStateOf(context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) }
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { allowed = it }
    if (!allowed) {
        Say("The test needs the microphone. Nothing is saved or sent: this app cannot even use the network.")
        Pill("Allow the microphone", Modifier.fillMaxWidth(), R.drawable.ic_mic, strong = true) { ask.launch(Manifest.permission.RECORD_AUDIO) }
        return
    }
    var level by remember { mutableFloatStateOf(0f) }
    var failed by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        try {
            listen { level = it }
        } catch (stop: CancellationException) {
            throw stop
        } catch (_: Exception) {
            failed = true
        }
    }
    Say(if (failed) "The microphone did not start. Another app may be using it." else "Speak, then blow softly over the microphone. The bar has to follow you.")
    Meter(level)
}

/** Reports how loud it is, from 0 at -60 dB to 1 at full scale. */
@SuppressLint("MissingPermission")
private suspend fun listen(report: (Float) -> Unit) = withContext(Dispatchers.IO) {
    val rate = 44_100
    val size = AudioRecord.getMinBufferSize(rate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT).coerceAtLeast(4096)
    val record = AudioRecord(MediaRecorder.AudioSource.MIC, rate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, size)
    try {
        record.startRecording()
        check(record.recordingState == AudioRecord.RECORDSTATE_RECORDING)
        val block = ShortArray(2048)
        while (isActive) {
            val read = record.read(block, 0, block.size)
            check(read >= 0)
            report(loudness(block, read))
        }
    } finally {
        record.release()
    }
}

internal fun loudness(block: ShortArray, count: Int): Float {
    if (count <= 0) return 0f
    var sum = 0.0
    for (index in 0 until count) sum += block[index].toDouble() * block[index]
    val size = sqrt(sum / count) / Short.MAX_VALUE
    return if (size <= 0) 0f else ((20 * log10(size) + 60) / 60).toFloat().coerceIn(0f, 1f)
}

@Composable
private fun vibrationTest(): Boolean {
    val context = LocalContext.current
    val vibrator = remember { context.getSystemService(Vibrator::class.java) }
    if (!vibrator.hasVibrator()) return missing("This phone has no vibration motor.")
    Say("Hold the phone and try both. They vibrate like an alarm, so silent mode does not stop them. If nothing happens, see whether vibration is off in the settings.")
    Pill("One long pulse", Modifier.fillMaxWidth(), R.drawable.ic_vibrate, strong = true) {
        vibrator.pulse(VibrationEffect.createOneShot(800, VibrationEffect.DEFAULT_AMPLITUDE))
    }
    Pill("Three pulses", Modifier.fillMaxWidth(), R.drawable.ic_vibrate, strong = true) {
        vibrator.pulse(VibrationEffect.createWaveform(longArrayOf(0, 400, 300, 400, 300, 600), intArrayOf(0, 90, 0, 170, 0, 255), -1))
    }
    Say(if (vibrator.hasAmplitudeControl()) "Each of the three has to be stronger than the one before." else "This motor has one strength only, so the three feel the same.")
    return true
}

/**
 * Android drops vibrations without a purpose, and says nothing, when those of media are off or the battery saver is on.
 * Alarms get through.
 */
@Suppress("DEPRECATION")
private fun Vibrator.pulse(effect: VibrationEffect) {
    cancel()
    if (Build.VERSION.SDK_INT >= 33) vibrate(effect, VibrationAttributes.createForUsage(VibrationAttributes.USAGE_ALARM))
    else vibrate(effect, AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).build())
}

@Composable
private fun ButtonTest() {
    DisposableEffect(Unit) {
        Pad.start(volume = true)
        onDispose { Pad.stop() }
    }
    Say("Press both volume buttons. The power button cannot be tested from an app: it belongs to the system.")
    listOf(KeyEvent.KEYCODE_VOLUME_UP to "Volume up", KeyEvent.KEYCODE_VOLUME_DOWN to "Volume down").forEach { (key, name) ->
        Lamp(name, key in Pad.pressed, key in Pad.seen, Modifier.fillMaxWidth())
    }
}

/** Lights up while pressed, and keeps a tick once it was. */
@Composable
private fun Lamp(name: String, on: Boolean, seen: Boolean, modifier: Modifier = Modifier) {
    val look = LocalLook.current
    val ink = if (on) look.accentInk else look.ink
    Row(
        modifier.glass(CircleShape, if (on) look.accent else look.pane).padding(horizontal = 16.dp, vertical = 11.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        if (seen) Glyph(R.drawable.ic_check, if (on) ink else look.good, size = 18.dp, description = "Pressed")
        Text(name, style = MaterialTheme.typography.labelLarge, color = ink)
    }
}

private data class Live(val type: Int, val name: String, val hint: String, val unit: String)

@Composable
private fun sensorTest(): Boolean {
    val context = LocalContext.current
    val manager = remember { context.getSystemService(SensorManager::class.java) }
    val kinds = remember {
        listOf(
            Live(Sensor.TYPE_ACCELEROMETER, "Accelerometer", "Tilt the phone", "m/s²"),
            Live(Sensor.TYPE_GYROSCOPE, "Gyroscope", "Turn it quickly", "rad/s"),
            Live(Sensor.TYPE_MAGNETIC_FIELD, "Compass", "Turn it slowly, away from metal", "µT"),
            Live(Sensor.TYPE_LIGHT, "Light", "Move it to a lamp, then to the dark", "lux"),
            Live(Sensor.TYPE_PRESSURE, "Barometer", "It changes with height and weather", "hPa"),
        ).mapNotNull { kind -> manager.getDefaultSensor(kind.type)?.let { kind to it } }
    }
    val values = remember { mutableStateMapOf<Int, List<Float>>() }
    val moved = remember { mutableStateListOf<Int>() }
    DisposableEffect(Unit) {
        val first = mutableMapOf<Int, List<Float>>()
        val listener = object : SensorEventListener {
            override fun onSensorChanged(event: SensorEvent) {
                val now = event.values.take(3)
                values[event.sensor.type] = now
                val before = first.getOrPut(event.sensor.type) { now }
                if (event.sensor.type !in moved && now.zip(before).any { (a, b) -> kotlin.math.abs(a - b) > max(0.15f, kotlin.math.abs(b) * 0.1f) }) moved += event.sensor.type
            }

            override fun onAccuracyChanged(sensor: Sensor, accuracy: Int) = Unit
        }
        kinds.forEach { (_, sensor) -> manager.registerListener(listener, sensor, SensorManager.SENSOR_DELAY_UI) }
        onDispose { manager.unregisterListener(listener) }
    }
    if (kinds.isEmpty()) return missing("This phone lists none of the usual sensors.")
    val look = LocalLook.current
    kinds.forEach { (kind, _) ->
        Pane {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(kind.name, style = MaterialTheme.typography.bodyLarge, color = look.ink)
                    Text(kind.hint, style = MaterialTheme.typography.bodySmall, color = look.ink2)
                }
                if (kind.type in moved) Glyph(R.drawable.ic_circle_check, look.good, description = "It reacts")
            }
            val now = values[kind.type]
            val single = kind.type in setOf(Sensor.TYPE_LIGHT, Sensor.TYPE_PRESSURE)
            Text(
                now?.let { (if (single) it.take(1) else it).joinToString("   ") { value -> "%.1f".format(value) } + " ${kind.unit}" } ?: "Waiting…",
                style = MaterialTheme.typography.bodyMedium,
                color = look.ink,
                modifier = Modifier.padding(top = 6.dp),
            )
        }
    }
    return true
}

@Composable
private fun torchTest(): Boolean {
    val context = LocalContext.current
    val manager = remember { context.getSystemService(CameraManager::class.java) }
    val camera = remember {
        attempt { manager.cameraIdList.firstOrNull { manager.getCameraCharacteristics(it)[CameraCharacteristics.FLASH_INFO_AVAILABLE] == true } }
    } ?: return missing("This phone lists no flash.")
    var on by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    DisposableEffect(Unit) { onDispose { attempt { manager.setTorchMode(camera, false) } } }
    Say(if (failed) "The light did not start. Another app may be using the camera, or the battery is too low." else "Do not look straight into it.")
    Pill(if (on) "Turn off" else "Turn on", Modifier.fillMaxWidth(), R.drawable.ic_flashlight, strong = true) {
        failed = attempt { manager.setTorchMode(camera, !on) } == null
        if (!failed) on = !on
    }
    return true
}

@Composable
private fun controllerTest(): Boolean {
    DisposableEffect(Unit) {
        Pad.start(controller = true)
        onDispose { Pad.stop() }
    }
    val found = live(1500) { Attached.controllers() }.orEmpty()
    val device = Pad.device?.let(InputDevice::getDevice) ?: found.firstOrNull()
        ?: return missing("Connect a controller by USB or Bluetooth, then press one of its buttons.")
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

private val triggers = listOf("Left trigger" to listOf(MotionEvent.AXIS_LTRIGGER, MotionEvent.AXIS_BRAKE), "Right trigger" to listOf(MotionEvent.AXIS_RTRIGGER, MotionEvent.AXIS_GAS))

class Gamepad(val name: String, val vendor: Int, val right: Pair<Int, Int>?, val triggers: List<Pair<String, List<Int>>>, val rumble: () -> Unit)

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
        Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            sticks.forEach { (name, axes) ->
                val x = Pad.axes[axes.first] ?: 0f
                val y = Pad.axes[axes.second] ?: 0f
                Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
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
                    drift[name]?.let {
                        Text("${it.percent.short()}% at rest", style = MaterialTheme.typography.bodyMedium, color = look.of(it.level), textAlign = TextAlign.Center)
                        Text(it.meaning, style = MaterialTheme.typography.bodySmall, color = look.ink2, textAlign = TextAlign.Center)
                    }
                }
            }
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
        Text(
            if (Pad.axes.isEmpty()) "Move both sticks around first." else "Move both sticks, let them go, then measure.",
            style = MaterialTheme.typography.bodySmall,
            color = look.ink3,
            modifier = Modifier.padding(top = 8.dp),
        )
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
