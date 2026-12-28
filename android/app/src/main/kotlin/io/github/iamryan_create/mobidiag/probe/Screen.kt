package io.github.iamryan_create.mobidiag.probe

import android.content.Context
import android.hardware.display.DisplayManager
import android.os.Build
import android.util.DisplayMetrics
import android.view.Display
import io.github.iamryan_create.mobidiag.Group
import io.github.iamryan_create.mobidiag.attempt
import io.github.iamryan_create.mobidiag.facts
import io.github.iamryan_create.mobidiag.short
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

object Screen {
    fun displays(context: Context): List<Display> = context.getSystemService(DisplayManager::class.java).displays.toList()

    fun read(context: Context): List<Group> = displays(context).filter { it.displayId == Display.DEFAULT_DISPLAY }.map { describe(context, it, null) }

    fun describe(context: Context, display: Display, title: String?): Group {
        val metrics = context.createDisplayContext(display).resources.displayMetrics
        val mode = display.mode
        val short = min(mode.physicalWidth, mode.physicalHeight)
        val long = max(mode.physicalWidth, mode.physicalHeight)
        return facts(title) {
            add("Resolution", "$long × $short")
            val inches = inches(mode.physicalWidth, mode.physicalHeight, metrics)
            add("Size", inches?.let { "${it.short()}″" }, "From the density that the phone reports, which some makers round.")
            add("Density", inches?.let { "${(hypot(long.toDouble(), short.toDouble()) / it).roundToInt()} pixels per inch" })
            add("Proportions", "${(long * 9.0 / short).short()} : 9")
            add("Refresh rate now", "${display.refreshRate.roundToInt()} Hz")
            add("It can do", rates(display.supportedModes.map { it.refreshRate }))
            add("HDR", hdr(display))
            yes("Wide colours", display.isWideColorGamut)
            if (Build.VERSION.SDK_INT >= 29) add("Cut-out", attempt { display.cutout }?.boundingRects?.size?.let { if (it == 1) "1 hole or notch" else "$it" })
            add("Scale of apps", "${metrics.densityDpi} dpi")
        }
    }

    fun rates(all: List<Float>): String = all.map { it.roundToInt() }.distinct().sorted().joinToString { "$it" } + " Hz"

    private fun inches(width: Int, height: Int, metrics: DisplayMetrics): Double? =
        hypot(width / metrics.xdpi.toDouble(), height / metrics.ydpi.toDouble()).takeIf { it in 1.0..120.0 }

    @Suppress("DEPRECATION")
    private fun hdr(display: Display): String {
        val types = if (Build.VERSION.SDK_INT >= 34) display.mode.supportedHdrTypes else attempt { display.hdrCapabilities?.supportedHdrTypes }
        return types?.toList()?.mapNotNull {
            when (it) {
                1 -> "Dolby Vision"
                2 -> "HDR10"
                3 -> "HLG"
                4 -> "HDR10+"
                else -> null
            }
        }?.takeIf { it.isNotEmpty() }?.joinToString() ?: "No"
    }
}
