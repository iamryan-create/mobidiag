package io.github.iamryan_create.mobidiag.ui

import android.os.Build
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.BlurEffect
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.TileMode
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.layer.GraphicsLayer
import androidx.compose.ui.graphics.layer.drawLayer
import androidx.compose.ui.graphics.rememberGraphicsLayer
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import io.github.iamryan_create.mobidiag.Level
import io.github.iamryan_create.mobidiag.R

/** Soft light in three colours, behind everything. */
@Composable
fun Modifier.backdrop(): Modifier {
    val look = LocalLook.current
    return drawBehind {
        drawRect(look.ground)
        val reach = maxOf(size.width, size.height * 0.6f)
        listOf(Offset(0.1f, 0.05f), Offset(1f, 0.38f), Offset(0.05f, 0.9f)).forEachIndexed { index, place ->
            val centre = Offset(size.width * place.x, size.height * place.y)
            drawRect(Brush.radialGradient(listOf(look.lights[index], look.lights[index].copy(alpha = 0f)), centre, reach))
        }
    }
}

/** Light catches the edge of the glass at two opposite corners. */
@Composable
fun Modifier.glass(shape: Shape = RoundedCornerShape(22.dp), tint: Color = LocalLook.current.pane): Modifier {
    val edge = LocalLook.current.edge
    val brush = Brush.linearGradient(
        0f to edge,
        0.35f to edge.copy(alpha = edge.alpha * 0.22f),
        0.65f to edge.copy(alpha = edge.alpha * 0.22f),
        1f to edge.copy(alpha = edge.alpha * 0.8f),
    )
    return clip(shape).background(tint).border(1.dp, brush, shape)
}

@Composable
fun Pane(
    modifier: Modifier = Modifier,
    title: String? = null,
    icon: Int? = null,
    padding: PaddingValues = PaddingValues(18.dp),
    content: @Composable ColumnScope.() -> Unit,
) {
    Column(modifier.fillMaxWidth().glass().padding(padding)) {
        if (title != null) {
            Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(bottom = 6.dp)) {
                if (icon != null) Glyph(icon, LocalLook.current.accent, Modifier.padding(end = 10.dp))
                Text(title, style = MaterialTheme.typography.titleMedium, color = LocalLook.current.ink)
            }
        }
        content()
    }
}

/** What lies under the bar, so that the bar can show it blurred. */
class Under(val layer: GraphicsLayer)

@Composable
fun rememberUnder(): Under {
    val layer = rememberGraphicsLayer()
    return remember(layer) { Under(layer) }
}

fun Modifier.under(under: Under): Modifier = if (Build.VERSION.SDK_INT < 31) this else drawWithContent {
    under.layer.record { this@drawWithContent.drawContent() }
    drawLayer(under.layer)
}

/** Glass that blurs what passes under it, from Android 12; almost solid before. */
@Composable
fun Frosted(under: Under, shape: Shape, modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    val look = LocalLook.current
    if (Build.VERSION.SDK_INT < 31) {
        Box(modifier.glass(shape, if (look.dark) Color(0xF2222A2C) else Color(0xF7FFFFFF))) { content() }
        return
    }
    var place by remember { mutableStateOf(Offset.Zero) }
    val blurred = rememberGraphicsLayer()
    Box(modifier.onGloballyPositioned { place = it.positionInRoot() }.clip(shape)) {
        Box(
            Modifier.matchParentSize().drawBehind {
                blurred.renderEffect = BlurEffect(24.dp.toPx(), 24.dp.toPx(), TileMode.Clamp)
                blurred.record { translate(-place.x, -place.y) { drawLayer(under.layer) } }
                drawLayer(blurred)
            }.glass(shape, look.bar),
        )
        content()
    }
}

@Composable
fun Glyph(icon: Int, tint: Color, modifier: Modifier = Modifier, size: Dp = 22.dp, description: String? = null) {
    Icon(painterResource(icon), description, modifier.size(size), tint)
}

@Composable
fun RoundButton(icon: Int, description: String, under: Under? = null, onClick: () -> Unit) {
    val look = LocalLook.current
    val press = Modifier.size(48.dp).clip(CircleShape).clickable(role = Role.Button, onClick = onClick)
    val inside: @Composable () -> Unit = {
        Box(press, contentAlignment = Alignment.Center) { Glyph(icon, look.ink, description = description) }
    }
    if (under == null) Box(Modifier.glass(CircleShape)) { inside() } else Frosted(under, CircleShape) { inside() }
}

@Composable
fun Pill(text: String, modifier: Modifier = Modifier, icon: Int? = null, strong: Boolean = false, enabled: Boolean = true, onClick: () -> Unit) {
    val look = LocalLook.current
    val ink = (if (strong) look.accentInk else look.ink).copy(alpha = if (enabled) 1f else 0.45f)
    val surface = if (strong) Modifier.clip(CircleShape).background(look.accent.copy(alpha = if (enabled) 1f else 0.4f)) else Modifier.glass(CircleShape, look.chosen)
    Row(
        modifier.then(surface).clickable(enabled, role = Role.Button, onClick = onClick).defaultMinSize(minHeight = 48.dp).padding(horizontal = 20.dp),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (icon != null) Glyph(icon, ink, Modifier.padding(end = 8.dp), size = 18.dp)
        Text(text, style = MaterialTheme.typography.labelLarge, color = ink)
    }
}

@Composable
fun Meter(share: Float, modifier: Modifier = Modifier, colour: Color = LocalLook.current.accent) {
    Box(modifier.fillMaxWidth().height(6.dp).clip(CircleShape).background(LocalLook.current.line)) {
        Box(Modifier.fillMaxWidth(share.coerceIn(0f, 1f)).fillMaxSize().clip(CircleShape).background(colour))
    }
}

fun levelIcon(level: Level): Int = when (level) {
    Level.Good -> R.drawable.ic_circle_check
    Level.Info -> R.drawable.ic_info
    Level.Warning -> R.drawable.ic_triangle_alert
    Level.Critical -> R.drawable.ic_octagon_alert
}
