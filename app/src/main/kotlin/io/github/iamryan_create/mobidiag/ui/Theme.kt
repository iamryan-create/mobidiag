package io.github.iamryan_create.mobidiag.ui

import android.content.Context
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import io.github.iamryan_create.mobidiag.Level
import io.github.iamryan_create.mobidiag.R

enum class Ground(val title: String) { System("System"), Black("Black"), White("White") }

/** The colour of the interface: one shade for black, a darker one for white, both easy to read there. */
enum class Accent(val title: String, val onBlack: Color, val onWhite: Color) {
    Teal("Teal", Color(0xFF4FD8CF), Color(0xFF0F766E)),
    Red("Red", Color(0xFFFF5252), Color(0xFFC62828)),
    Orange("Orange", Color(0xFFFF9233), Color(0xFFB04A08)),
    Yellow("Yellow", Color(0xFFFFD23F), Color(0xFF7D5A00)),
    Green("Green", Color(0xFF3DDC84), Color(0xFF0F7A3D)),
    Blue("Blue", Color(0xFF5AA9FF), Color(0xFF1D5FD1)),
    Purple("Purple", Color(0xFFB388FF), Color(0xFF6D3FD1)),
    Pink("Pink", Color(0xFFFF6FB5), Color(0xFFB8256E)),
    Grey("Grey", Color(0xFFE6E6E6), Color(0xFF3A3A3A)),
}

/** What the user chose, kept on the phone. */
class Taste(context: Context) {
    private val store = context.getSharedPreferences("taste", Context.MODE_PRIVATE)
    var ground by mutableStateOf(Ground.entries.find { it.name == store.getString("ground", null) } ?: Ground.System)
        private set
    var accent by mutableStateOf(Accent.entries.find { it.name == store.getString("accent", null) } ?: Accent.Teal)
        private set

    fun choose(ground: Ground = this.ground, accent: Accent = this.accent) {
        this.ground = ground
        this.accent = accent
        store.edit().putString("ground", ground.name).putString("accent", accent.name).apply()
    }
}

/** Plain black or plain white, with one colour for everything that can be touched or measured. */
@Immutable
data class Look(
    val dark: Boolean,
    val accent: Color,
    val ground: Color = if (dark) Color.Black else Color.White,
    val ink: Color = if (dark) Color(0xFFF5F5F5) else Color(0xFF111111),
    val ink2: Color = if (dark) Color(0xFFBDBDBD) else Color(0xFF454545),
    val ink3: Color = if (dark) Color(0xFF9C9C9C) else Color(0xFF5E5E5E),
    val line: Color = if (dark) Color(0x1FFFFFFF) else Color(0x17000000),
    val pane: Color = if (dark) Color(0xFF0D0D0D) else Color(0xFFFAFAFA),
    val bar: Color = if (dark) Color(0xB30D0D0D) else Color(0xB3FFFFFF),
    val edge: Color = accent.copy(alpha = if (dark) 0.55f else 0.45f),
    val chosen: Color = accent.copy(alpha = if (dark) 0.20f else 0.13f),
    val accentInk: Color = if (dark) Color(0xFF0B0B0B) else Color.White,
    val good: Color = if (dark) Color(0xFF2FC54A) else Color(0xFF0A7A1A),
    val warning: Color = if (dark) Color(0xFFFBB315) else Color(0xFF8F5D00),
    val critical: Color = if (dark) Color(0xFFF26D6E) else Color(0xFFCF2F30),
) {
    fun of(level: Level) = when (level) {
        Level.Good -> good
        Level.Info -> ink3
        Level.Warning -> warning
        Level.Critical -> critical
    }
}

val LocalLook = staticCompositionLocalOf { Look(true, Accent.Teal.onBlack) }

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
fun AppTheme(ground: Ground = Ground.System, accent: Accent = Accent.Teal, content: @Composable () -> Unit) {
    val dark = ground == Ground.Black || (ground == Ground.System && isSystemInDarkTheme())
    val look = remember(dark, accent) { Look(dark, if (dark) accent.onBlack else accent.onWhite) }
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
