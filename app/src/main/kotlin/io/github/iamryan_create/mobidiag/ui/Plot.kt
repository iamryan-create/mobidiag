package io.github.iamryan_create.mobidiag.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.dp

/** The last [slots] values, the newest on the right, from zero. */
@Composable
fun Plot(values: List<Float>, slots: Int = 60) {
    val look = LocalLook.current
    Canvas(Modifier.fillMaxWidth().height(72.dp)) {
        drawLine(look.line, Offset(0f, size.height), Offset(size.width, size.height), 1.dp.toPx())
        if (values.isEmpty()) return@Canvas
        val top = maxOf(values.max() * 1.15f, 0.5f)
        val step = size.width / (slots - 1)
        fun place(index: Int) = Offset(size.width - (values.size - 1 - index) * step, size.height * (1 - values[index] / top))
        val path = Path()
        values.indices.forEach { place(it).let { at -> if (it == 0) path.moveTo(at.x, at.y) else path.lineTo(at.x, at.y) } }
        drawPath(path, look.accent, style = Stroke(2.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
        drawCircle(look.accent, 4.dp.toPx(), place(values.lastIndex).let { it.copy(x = it.x - 4.dp.toPx()) })
    }
}
