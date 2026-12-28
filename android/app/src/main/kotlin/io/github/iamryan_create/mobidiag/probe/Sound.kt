package io.github.iamryan_create.mobidiag.probe

import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioDeviceInfo
import android.media.AudioManager
import android.media.MediaCodecList
import android.os.Build
import android.os.Vibrator
import io.github.iamryan_create.mobidiag.Group
import io.github.iamryan_create.mobidiag.facts

object Sound {
    fun read(context: Context): List<Group> {
        val audio = context.getSystemService(AudioManager::class.java)
        val own = audio.getDevices(AudioManager.GET_DEVICES_INPUTS or AudioManager.GET_DEVICES_OUTPUTS).filter { it.type in builtIn }
        @Suppress("DEPRECATION")
        val vibrator = context.getSystemService(Vibrator::class.java)
        return listOf(
            facts("Built in") {
                builtIn.forEach { (type, name) -> own.count { it.type == type }.takeIf { it > 0 }?.let { add(name, if (it == 1) "Yes" else "$it") } }
                add("Sample rate", audio.getProperty(AudioManager.PROPERTY_OUTPUT_SAMPLE_RATE)?.let { "$it Hz" })
                yes("Low delay", context.packageManager.hasSystemFeature(PackageManager.FEATURE_AUDIO_LOW_LATENCY))
                yes("Professional audio", context.packageManager.hasSystemFeature(PackageManager.FEATURE_AUDIO_PRO))
            },
            facts("Vibration") {
                yes("Vibrates", vibrator.hasVibrator())
                yes("In different strengths", vibrator.hasAmplitudeControl())
                if (Build.VERSION.SDK_INT >= 34) add("Resonance", vibrator.resonantFrequency.takeIf { it > 0 }?.let { "${it.toInt()} Hz" })
            },
            codecs(),
        )
    }

    private fun codecs(): Group {
        val all = MediaCodecList(MediaCodecList.REGULAR_CODECS).codecInfos
        return facts("Video in hardware") {
            if (Build.VERSION.SDK_INT < 29) return@facts
            for ((mime, name) in videos) {
                val made = all.filter { it.isHardwareAccelerated && mime in it.supportedTypes.map(String::lowercase) }
                val ways = listOfNotNull("plays".takeIf { made.any { !it.isEncoder } }, "records".takeIf { made.any { it.isEncoder } })
                add(name, ways.joinToString(" and ").ifEmpty { "No" }.replaceFirstChar(Char::uppercase))
            }
        }
    }

    private val videos = listOf(
        "video/avc" to "H.264",
        "video/hevc" to "H.265 (HEVC)",
        "video/x-vnd.on2.vp9" to "VP9",
        "video/av01" to "AV1",
        "video/dolby-vision" to "Dolby Vision",
    )

    private val builtIn = mapOf(
        AudioDeviceInfo.TYPE_BUILTIN_SPEAKER to "Loudspeaker",
        AudioDeviceInfo.TYPE_BUILTIN_EARPIECE to "Earpiece",
        AudioDeviceInfo.TYPE_BUILTIN_MIC to "Microphones",
    )
}
