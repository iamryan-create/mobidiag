package io.github.iamryan_create.mobidiag

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioDeviceInfo
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioTrack
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import kotlin.coroutines.coroutineContext
import kotlin.math.PI
import kotlin.math.pow
import kotlin.math.sin

/** Shakes water or dust out of the loudspeaker with a loud low sound, and sees that it is not done too often. */
class Care(context: Context) {
    enum class Dirt(val title: String) { Water("Water"), Dust("Dust") }

    private val store = context.getSharedPreferences("care", Context.MODE_PRIVATE)
    private val audio = context.getSystemService(AudioManager::class.java)

    private var runs: List<Long>
        get() = store.getString("runs", "").orEmpty().split(' ').mapNotNull(String::toLongOrNull)
        set(value) = store.edit().putString("runs", value.takeLast(MOST).joinToString(" ")).apply()

    /** How long the speaker still has to rest, in milliseconds. */
    fun rest(now: Long = System.currentTimeMillis()) = rest(runs, now)

    /** As loud as this is, it must never reach somebody's ears. */
    fun headphones(): Boolean = audio.getDevices(AudioManager.GET_DEVICES_OUTPUTS).any { it.type !in OWN }

    /** Plays the sound with the volume all the way up through the phone's own speaker, then puts the volume back. */
    suspend fun play(dirt: Dirt) = withContext(Dispatchers.IO) {
        if (headphones()) return@withContext
        runs = runs + System.currentTimeMillis()
        val before = audio.getStreamVolume(AudioManager.STREAM_MUSIC)
        val size = AudioTrack.getMinBufferSize(RATE, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT).coerceAtLeast(RATE / 5)
        val track = AudioTrack(
            AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build(),
            AudioFormat.Builder().setSampleRate(RATE).setEncoding(AudioFormat.ENCODING_PCM_16BIT).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build(),
            size,
            AudioTrack.MODE_STREAM,
            AudioManager.AUDIO_SESSION_ID_GENERATE,
        )
        try {
            audio.getDevices(AudioManager.GET_DEVICES_OUTPUTS).firstOrNull { it.type == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER }?.let(track::setPreferredDevice)
            attempt { audio.setStreamVolume(AudioManager.STREAM_MUSIC, audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC), 0) }
            track.play()
            val sound = Sound(dirt)
            val block = ShortArray(RATE / 20)
            while (sound.fill(block)) {
                coroutineContext.ensureActive()
                if (track.write(block, 0, block.size) < 0) break
            }
            track.stop()
        } finally {
            track.release()
            attempt { audio.setStreamVolume(AudioManager.STREAM_MUSIC, before, 0) }
        }
    }

    /** The samples, one block after the other. */
    class Sound(private val dirt: Dirt) {
        private var frame = 0
        private var phase = 0.0

        fun fill(block: ShortArray): Boolean {
            if (frame >= SECONDS * RATE) return false
            for (index in block.indices) block[index] = (next() * Short.MAX_VALUE).toInt().toShort()
            return true
        }

        /** Three seconds of sound and one of silence, in which the drops fall and the speaker cools down. */
        private fun next(): Double {
            val second = frame++ / RATE.toDouble()
            val part = second % 4
            if (part >= 3 || second >= SECONDS) return 0.0
            val pitch = when (dirt) {
                Dirt.Water -> 165.0
                Dirt.Dust -> 150 * 4.0.pow(part % 1)
            }
            phase = (phase + 2 * PI * pitch / RATE) % (2 * PI)
            return sin(phase) * minOf(1.0, part * 10, (3 - part) * 10) * LEVEL
        }
    }

    companion object {
        const val RATE = 48_000
        const val SECONDS = 12

        /** Not all the way up: a steady note at full scale heats a speaker much more than music does. */
        const val LEVEL = 0.6
        const val MOST = 3
        const val PAUSE = 2 * 60_000L
        const val HOUR = 60 * 60_000L

        private val OWN = setOf(AudioDeviceInfo.TYPE_BUILTIN_SPEAKER, AudioDeviceInfo.TYPE_BUILTIN_EARPIECE, AudioDeviceInfo.TYPE_TELEPHONY, AudioDeviceInfo.TYPE_BUILTIN_SPEAKER_SAFE, AudioDeviceInfo.TYPE_REMOTE_SUBMIX)

        /** Two minutes after each time, and three times in an hour at most. */
        fun rest(runs: List<Long>, now: Long): Long {
            val recent = runs.filter { it in now - HOUR..now }.sorted()
            val last = recent.lastOrNull() ?: return 0
            val until = if (recent.size >= MOST) recent[recent.size - MOST] + HOUR else 0
            return maxOf(0, last + PAUSE - now, until - now)
        }
    }
}
