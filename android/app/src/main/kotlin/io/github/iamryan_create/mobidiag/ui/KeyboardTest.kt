package io.github.iamryan_create.mobidiag.ui

import android.view.InputDevice
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.PathOperation
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import io.github.iamryan_create.mobidiag.KeyTest
import io.github.iamryan_create.mobidiag.Keyboard
import io.github.iamryan_create.mobidiag.KeyboardLook
import io.github.iamryan_create.mobidiag.Keymap
import io.github.iamryan_create.mobidiag.Level
import io.github.iamryan_create.mobidiag.R
import io.github.iamryan_create.mobidiag.probe.Attached
import kotlin.math.min

@Composable
internal fun keyboardTest(): Boolean {
    DisposableEffect(Unit) {
        Keyboard.start()
        onDispose { Keyboard.stop() }
    }
    val context = LocalContext.current
    val shape = remember { KeyboardLook(context) }
    val found = live(1500) { Attached.keyboards() }.orEmpty()
    val device = Keyboard.device?.let(InputDevice::getDevice) ?: found.firstOrNull()
    if (device == null) {
        Say("Connect a keyboard by USB or Bluetooth, then press its keys.")
        Pane(title = "Nothing happens?", icon = R.drawable.ic_plug) {
            Text(
                "By cable, some phones want OTG switched on in their settings, and a keyboard with a large plug needs an adapter. Over Bluetooth, pair it in Android's settings first.",
                style = MaterialTheme.typography.bodyMedium,
                color = LocalLook.current.ink2,
            )
        }
        return false
    }
    KeyboardPanes(device.name, Keyboard.test, shape) { Keyboard.startOver() }
    return true
}

@Composable
fun KeyboardPanes(name: String, test: KeyTest, shape: KeyboardLook, startOver: () -> Unit) {
    val look = LocalLook.current
    val plan = remember(shape.language, shape.size) { Keymap.plan(shape.language, shape.size) }
    val missing = test.missing(plan)
    val waiting = missing.filter { it !in Keymap.reserved }
    Column {
        Text(name, style = MaterialTheme.typography.titleMedium, color = look.ink)
        Text(
            when {
                test.tried.isEmpty() -> "Press each key once and it lights up. What you type is not kept."
                waiting.isEmpty() -> "They all answer"
                else -> "${waiting.size} ${if (waiting.size == 1) "key" else "keys"} still to press"
            },
            style = MaterialTheme.typography.bodyMedium,
            color = look.ink2,
        )
    }
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        // On a narrow display what is right of the letters goes below them.
        val main = plan.filter { it.x < Keymap.SIDE - 0.1f }
        val side = plan - main.toSet()
        if (side.isEmpty() || maxWidth > 560.dp) {
            Drawing(plan, test, maxWidth.value / plan.maxOf { it.x + it.width })
        } else {
            val unit = maxWidth.value / 15f
            Column(verticalArrangement = Arrangement.spacedBy(14.dp), horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
                Drawing(main, test, unit)
                Drawing(side.map { key -> key.copy(x = key.x - Keymap.SIDE, y = key.y - side.minOf { it.y }) }, test, unit)
            }
        }
    }
    Text("Touch a key that your keyboard does not have, and it is left out. Fn, Print Screen, Scroll Lock and Pause are not drawn: the keyboard or the system keeps them for itself.", style = MaterialTheme.typography.bodySmall, color = look.ink3)
    if (test.tried.isNotEmpty()) Findings(test, shape, plan, waiting, missing - waiting.toSet())
    Pane(title = "What it looks like", icon = R.drawable.ic_keyboard) {
        Choice(Keymap.Size.entries.map { it to it.title }, shape.size) { shape.choose(size = it) }
        Choice(Keymap.Language.entries.map { it to it.title }, shape.language, Modifier.padding(top = 10.dp)) { shape.choose(language = it) }
    }
    if (test.tried.isNotEmpty()) Pill("Start over", Modifier.fillMaxWidth(), onClick = startOver)
}

@Composable
private fun Findings(test: KeyTest, shape: KeyboardLook, plan: List<Keymap.Key>, waiting: List<Int>, kept: List<Int>) {
    // No commas: the comma is a key too.
    fun names(codes: List<Int>): String = codes.take(14).joinToString(" · ") { Keymap.name(it, shape.language) } + if (codes.size > 14) " and ${codes.size - 14} more" else ""
    Pane(title = "What it found", icon = R.drawable.ic_list_checks) {
        if (waiting.isNotEmpty()) {
            Finding(Level.Info, if (waiting.size == 1) "1 key has not answered yet" else "${waiting.size} keys have not answered yet", names(waiting))
        } else {
            Finding(Level.Good, "Every key answers", if (kept.isEmpty()) "Each one was pressed at least once." else "${names(kept)}: Android often keeps it for itself, so no answer here is no fault.")
        }
        if (test.bounced.isEmpty()) {
            Finding(Level.Good, "No key writes twice", "Every press so far was counted once.")
        } else {
            val times = test.bounced.toSortedMap().entries.joinToString(" · ") { (code, count) -> "${Keymap.name(code, shape.language)} ($count×)" }
            Finding(Level.Warning, "Some keys write twice", "$times. It came down again less than ${KeyTest.BOUNCE} thousandths of a second after it was let go, which no finger does. Dust or a worn switch causes this. Press it slowly a few times to be sure.")
        }
        Finding(Level.Info, if (test.most > 1) "${test.most} at once" else "Keys held together", "Hold together the keys you need in a game: all of them have to light up. Simple keyboards lose the third or fourth.")
        val drawn = plan.map { it.code }.toSet()
        val others = test.tried.filter { it !in drawn }.sorted()
        if (others.isNotEmpty()) Finding(Level.Good, "Keys beyond the drawing", names(others))
    }
}

@Composable
private fun Finding(level: Level, name: String, text: String) {
    val look = LocalLook.current
    Row(Modifier.padding(vertical = 7.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Glyph(levelIcon(level), look.of(level), size = 20.dp)
        Column {
            Text(name, style = MaterialTheme.typography.labelLarge, color = look.ink)
            Text(text, style = MaterialTheme.typography.bodySmall, color = look.ink2)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun <T> Choice(options: List<Pair<T, String>>, chosen: T, modifier: Modifier = Modifier, choose: (T) -> Unit) {
    val look = LocalLook.current
    FlowRow(modifier.selectableGroup(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        options.forEach { (value, title) ->
            val on = value == chosen
            Text(
                title,
                Modifier.clip(CircleShape).background(if (on) look.accent else look.line).selectable(on, role = Role.RadioButton) { choose(value) }.padding(horizontal = 14.dp, vertical = 12.dp),
                style = MaterialTheme.typography.labelMedium,
                color = if (on) look.accentInk else look.ink,
            )
        }
    }
}

/** A text in its place on a key. */
private class Print(val laid: TextLayoutResult, val at: Offset, val faint: Boolean)

/** The keys, [unit] dp wide each. Shapes and texts are made once: a key that is pressed only changes their colours. */
@Composable
private fun Drawing(keys: List<Keymap.Key>, test: KeyTest, unit: Float) {
    val look = LocalLook.current
    val writer = rememberTextMeasurer(cacheSize = 0)
    val style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Medium)
    Spacer(
        Modifier.width((keys.maxOf { it.x + it.width } * unit).dp).height((keys.maxOf { it.y + it.height } * unit).dp)
            .semantics { contentDescription = "Drawing of the keyboard, ${test.tried.size} keys have answered" }
            .pointerInput(keys, test, unit) {
                detectTapGestures { at ->
                    val x = at.x / (unit * density)
                    val y = at.y / (unit * density)
                    keys.find { x >= it.x && x < it.x + it.width && y >= it.y && y < it.y + it.height }?.let { test.toggle(it.code) }
                }
            }
            .drawWithCache {
                val shapes = keys.map { outline(it, unit * density) }
                val prints = keys.map { prints(it, unit, writer, style) }
                val lit = look.accent.copy(alpha = if (look.dark) 0.28f else 0.20f)
                val well = look.line.copy(alpha = look.line.alpha * 0.5f)
                val edge = look.ink3.copy(alpha = 0.35f)
                val thin = Stroke(0.8f.dp.toPx())
                val thick = Stroke(1.5f.dp.toPx())
                val dotted = Stroke(0.8f.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(2.dp.toPx(), 2.dp.toPx())))
                onDrawBehind {
                    keys.forEachIndexed { index, key ->
                        val gone = key.code in test.absent
                        val down = key.code in test.pressed
                        val answered = key.code in test.tried
                        val worn = key.code in test.bounced
                        if (!gone) drawPath(shapes[index], if (down) look.accent else if (answered) lit else well)
                        drawPath(shapes[index], if (worn) look.warning else edge, style = if (gone) dotted else if (worn) thick else thin)
                        val ink = (if (down) look.accentInk else if (answered) look.ink else look.ink3).copy(alpha = if (gone) 0.45f else 1f)
                        arrows[key.code]?.let { arrow(key, it, unit * density, ink) }
                        prints[index].forEach { drawText(it.laid, if (it.faint) ink.copy(alpha = ink.alpha * 0.72f) else ink, it.at) }
                    }
                }
            },
    )
}

private fun Density.outline(key: Keymap.Key, unit: Float): Path {
    val gap = (unit * 0.05f).coerceAtLeast(1f)
    val radius = CornerRadius(min(unit * 0.2f, 9.dp.toPx()))
    val body = Path().apply { addRoundRect(RoundRect(Rect(Offset(key.x * unit, key.y * unit), Size(key.width * unit, key.height * unit)).deflate(gap), radius)) }
    if (key.notch == 0f) return body
    val top = Path().apply { addRoundRect(RoundRect(Rect(Offset((key.x - key.notch) * unit, key.y * unit), Size((key.width + key.notch) * unit, unit)).deflate(gap), radius)) }
    return Path.combine(PathOperation.Union, body, top)
}

private val arrows = mapOf(Keymap.UP to Offset(0f, -1f), Keymap.DOWN to Offset(0f, 1f), Keymap.LEFT to Offset(-1f, 0f), Keymap.RIGHT to Offset(1f, 0f))

private fun DrawScope.arrow(key: Keymap.Key, way: Offset, unit: Float, ink: Color) {
    val area = Rect(Offset(key.x, key.y) * unit, Size(key.width, key.height) * unit)
    val reach = min(unit * 0.13f, area.height * 0.17f)
    val tip = area.center + way * (reach * 0.5f)
    for (side in listOf(-1f, 1f)) drawLine(ink, tip, tip + Offset(-way.x + way.y * side, -way.y + way.x * side) * reach, (reach * 0.32f).coerceAtLeast(1.dp.toPx()), StrokeCap.Round)
}

/** What stands on the key. [unit] in dp: the texts follow the keys, not the size chosen for the texts of the system. */
private fun Density.prints(key: Keymap.Key, unit: Float, writer: TextMeasurer, style: TextStyle): List<Print> {
    if (key.text.isEmpty() || key.code in arrows) return emptyList()
    val area = Rect(Offset(key.x, key.y) * (unit * density), Size(key.width, key.height) * (unit * density))
    fun write(text: String, size: Float, middle: Offset, faint: Boolean = false): Print {
        fun lay(dp: Float) = writer.measure(text, style.copy(fontSize = dp.dp.toSp(), lineHeight = (dp * 1.2f).dp.toSp(), letterSpacing = 0.dp.toSp()), softWrap = false, maxLines = 1)
        val room = area.width - unit * density * 0.14f
        val laid = lay(size).let { if (it.size.width > room) lay(size * room / it.size.width) else it }
        return Print(laid, middle - Offset(laid.size.width / 2f, laid.size.height / 2f), faint)
    }
    if (key.above.isEmpty() || unit < 26) return listOf(write(key.text, if (key.text.length == 1) min(unit * 0.42f, 16f) else min(unit * 0.32f, 13f), area.center))
    val step = Offset(0f, unit * density * 0.21f)
    val size = min(unit * 0.3f, 13f)
    return listOf(write(key.text, size, area.center + step), write(key.above, size, area.center - step, faint = true))
}
