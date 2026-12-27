package io.github.iamryan_create.mobidiag.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import io.github.iamryan_create.mobidiag.Level
import io.github.iamryan_create.mobidiag.R

/** The colours of the desktop app. */
@Immutable
data class Look(
    val dark: Boolean,
    val ground: Color,
    val lights: List<Color>,
    val ink: Color,
    val ink2: Color,
    val ink3: Color,
    val line: Color,
    val pane: Color,
    val bar: Color,
    val chosen: Color,
    val edge: Color,
    val accent: Color,
    val accentInk: Color,
    val good: Color,
    val warning: Color,
    val critical: Color,
) {
    fun of(level: Level) = when (level) {
        Level.Good -> good
        Level.Info -> ink3
        Level.Warning -> warning
        Level.Critical -> critical
    }
}

private val night = Look(
    dark = true,
    ground = Color(0xFF0B1415),
    lights = listOf(Color(0xFF12403F), Color(0xFF27316A), Color(0xFF14402C)),
    ink = Color(0xFFF3F6F6),
    ink2 = Color(0xFFB7C0C1),
    ink3 = Color(0xFF9AA5A7),
    line = Color(0x1AFFFFFF),
    pane = Color(0x6B2E3638),
    bar = Color(0x99222A2C),
    chosen = Color(0x24FFFFFF),
    edge = Color(0x80FFFFFF),
    accent = Color(0xFF8FD8D6),
    accentInk = Color(0xFF0B1112),
    good = Color(0xFF2FC54A),
    warning = Color(0xFFFBB315),
    critical = Color(0xFFF26D6E),
)

private val day = Look(
    dark = false,
    ground = Color(0xFFEEF5F5),
    lights = listOf(Color(0xFFAFDEDB), Color(0xFFBCCBF2), Color(0xFFBDE6CB)),
    ink = Color(0xFF10181A),
    ink2 = Color(0xFF414C4F),
    ink3 = Color(0xFF515D60),
    line = Color(0x17000000),
    pane = Color(0x8CFFFFFF),
    bar = Color(0xA6FFFFFF),
    chosen = Color(0xE0FFFFFF),
    edge = Color(0xFFFFFFFF),
    accent = Color(0xFF1A6F6C),
    accentInk = Color(0xFFFFFFFF),
    good = Color(0xFF0A7A1A),
    warning = Color(0xFF8F5D00),
    critical = Color(0xFFCF2F30),
)

val LocalLook = staticCompositionLocalOf { night }

private val instrument = FontFamily(
    Font(R.font.instrument_sans_regular, FontWeight.Normal),
    Font(R.font.instrument_sans_medium, FontWeight.Medium),
    Font(R.font.instrument_sans_semibold, FontWeight.SemiBold),
)

private fun style(size: Int, line: Int, weight: FontWeight = FontWeight.Normal) =
    TextStyle(fontFamily = instrument, fontSize = size.sp, lineHeight = line.sp, fontWeight = weight)

private val type = Typography(
    headlineLarge = style(30, 36, FontWeight.SemiBold),
    titleLarge = style(20, 26, FontWeight.SemiBold),
    titleMedium = style(17, 23, FontWeight.SemiBold),
    bodyLarge = style(16, 22),
    bodyMedium = style(15, 21),
    bodySmall = style(13, 18),
    labelLarge = style(15, 20, FontWeight.Medium),
    labelMedium = style(12, 16, FontWeight.Medium),
)

@Composable
fun AppTheme(dark: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) {
    val look = if (dark) night else day
    val scheme = (if (dark) darkColorScheme() else lightColorScheme()).copy(
        primary = look.accent,
        onPrimary = look.accentInk,
        background = look.ground,
        onBackground = look.ink,
        surface = look.ground,
        onSurface = look.ink,
    )
    CompositionLocalProvider(LocalLook provides look) { MaterialTheme(scheme, typography = type, content = content) }
}
