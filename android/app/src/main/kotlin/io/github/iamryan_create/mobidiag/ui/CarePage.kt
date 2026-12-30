package io.github.iamryan_create.mobidiag.ui

import android.media.AudioDeviceCallback
import android.media.AudioDeviceInfo
import android.media.AudioManager
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import io.github.iamryan_create.mobidiag.Care
import io.github.iamryan_create.mobidiag.R
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** Pushes water and dust out of the loudspeaker. */
@Composable
fun CarePage(onClose: () -> Unit) {
    val context = LocalContext.current
    val look = LocalLook.current
    val scope = rememberCoroutineScope()
    val care = remember { Care(context) }
    var dirt by rememberSaveable { mutableStateOf(Care.Dirt.Water) }
    var headphones by remember { mutableStateOf(care.headphones()) }
    var job by remember { mutableStateOf<Job?>(null) }
    var sure by remember { mutableStateOf(false) }
    var since by remember { mutableLongStateOf(0L) }
    var now by remember { mutableLongStateOf(System.currentTimeMillis()) }

    // Headphones that connect in the middle would get it at full volume.
    DisposableEffect(Unit) {
        val audio = context.getSystemService(AudioManager::class.java)
        val watch = object : AudioDeviceCallback() {
            override fun onAudioDevicesAdded(added: Array<out AudioDeviceInfo>) = look()
            override fun onAudioDevicesRemoved(removed: Array<out AudioDeviceInfo>) = look()
            private fun look() {
                headphones = care.headphones()
                if (headphones) job?.cancel()
            }
        }
        audio.registerAudioDeviceCallback(watch, null)
        onDispose { audio.unregisterAudioDeviceCallback(watch) }
    }
    LifecycleEventEffect(Lifecycle.Event.ON_STOP) { job?.cancel() }
    LaunchedEffect(sure) {
        delay(5000)
        sure = false
    }
    LaunchedEffect(Unit) {
        while (true) {
            now = System.currentTimeMillis()
            delay(250)
        }
    }

    Sheet("Clear the speaker", onClose) {
        Pane {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Glyph(R.drawable.ic_triangle_alert, look.warning)
                Text("Use it rarely: it wears the speaker", style = MaterialTheme.typography.titleMedium, color = look.ink)
            }
            Text(
                "Loud low notes strain a speaker, and playing them often can damage it. Once or twice after it got wet is enough.",
                style = MaterialTheme.typography.bodyMedium,
                color = look.ink2,
                modifier = Modifier.padding(top = 8.dp),
            )
        }
        Say("A loud low sound shakes the speaker, so that drops and dust come out. It can help when the sound is muffled. It does not repair a phone that is wet inside.")
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Care.Dirt.entries.forEach { one -> Pill(one.title, Modifier.weight(1f), strong = one == dirt, enabled = job == null) { dirt = one } }
        }
        Pane {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf(
                    "Hold the phone with the speaker facing down.",
                    if (dirt == Care.Dirt.Water) "Wipe away the drops that come out." else "Brush the holes with something soft and dry first. For dust this helps less often.",
                    "Leave it to dry before you charge it.",
                ).forEachIndexed { index, step ->
                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text("${index + 1}", style = MaterialTheme.typography.bodyLarge, color = look.accent, modifier = Modifier.width(12.dp))
                        Text(step, style = MaterialTheme.typography.bodyLarge, color = look.ink)
                    }
                }
            }
        }
        val rest = care.rest(now)
        val playing = job != null
        if (!playing && headphones) Say("Disconnect the headphones first: this is far too loud for ears.")
        else if (!playing && rest > 0) Say("The speaker rests for ${clock(rest)}.")
        if (playing) Meter(((now - since) / (Care.SECONDS * 1000f)).coerceIn(0f, 1f))
        Pill(
            if (playing) "Stop" else if (sure) "It is loud. Touch again to start" else "Start, ${Care.SECONDS} seconds",
            Modifier.fillMaxWidth(),
            if (playing) R.drawable.ic_x else R.drawable.ic_volume_2,
            strong = true,
            enabled = playing || !headphones && rest == 0L,
        ) {
            if (playing) {
                job?.cancel()
            } else if (!sure) {
                sure = true
            } else {
                sure = false
                since = System.currentTimeMillis()
                job = scope.launch {
                    try {
                        care.play(dirt)
                    } finally {
                        job = null
                    }
                }
            }
        }
        Text(
            "It turns the volume up and puts it back afterwards. Three times in an hour at most, with a pause after each.",
            style = MaterialTheme.typography.bodySmall,
            color = look.ink2,
        )
    }
}

internal fun clock(milliseconds: Long): String {
    val seconds = (milliseconds + 999) / 1000
    return "%d:%02d".format(seconds / 60, seconds % 60)
}
