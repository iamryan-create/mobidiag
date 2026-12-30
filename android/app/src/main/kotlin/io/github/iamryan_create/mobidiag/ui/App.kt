package io.github.iamryan_create.mobidiag.ui

import android.content.Context
import android.content.Intent
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import io.github.iamryan_create.mobidiag.BuildConfig
import io.github.iamryan_create.mobidiag.Overview
import io.github.iamryan_create.mobidiag.Phone
import io.github.iamryan_create.mobidiag.R
import io.github.iamryan_create.mobidiag.Report
import io.github.iamryan_create.mobidiag.Results
import io.github.iamryan_create.mobidiag.Test
import io.github.iamryan_create.mobidiag.Topic
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.text.DateFormat
import java.util.Date

enum class Tab(val title: String, val icon: Int) {
    Phone("Phone", R.drawable.ic_smartphone),
    Devices("Devices", R.drawable.ic_usb),
    Tests("Tests", R.drawable.ic_list_checks),
}

/** Reads again and again while the page is in sight, away from the main thread. */
@Composable
fun <T> live(every: Long, key: Any? = Unit, read: () -> T): T? {
    val owner = LocalLifecycleOwner.current
    val value by produceState<T?>(null, key) {
        owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            while (true) {
                value = withContext(Dispatchers.IO) { read() }
                delay(every)
            }
        }
    }
    return value
}

@Composable
fun App(phone: Phone, results: Results, taste: Taste, crash: String? = null, start: Tab = Tab.Phone, topicAtStart: Topic? = null, testAtStart: Test? = null, lookAtStart: Boolean = false, careAtStart: Boolean = false) {
    var tab by rememberSaveable { mutableStateOf(start) }
    var topic by rememberSaveable { mutableStateOf(topicAtStart) }
    var test by rememberSaveable { mutableStateOf(testAtStart) }
    var looks by rememberSaveable { mutableStateOf(lookAtStart) }
    var care by rememberSaveable { mutableStateOf(careAtStart) }
    var overview by remember { mutableStateOf<Overview?>(null) }
    val pages = rememberSaveableStateHolder()
    val under = rememberUnder()

    val owner = LocalLifecycleOwner.current
    LaunchedEffect(phone) {
        owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            // The security chip needs about a second, so the rest is shown first.
            if (overview == null) overview = withContext(Dispatchers.IO) { phone.overview(complete = false) }
            while (true) {
                overview = withContext(Dispatchers.IO) { phone.overview(complete = true) }
                delay(10_000)
            }
        }
    }
    BackHandler(looks || care || topic != null || test != null || tab != Tab.Phone) {
        if (looks) looks = false else if (care) care = false else if (test != null) test = null else if (topic != null) topic = null else tab = Tab.Phone
    }

    Box(Modifier.fillMaxSize().background(LocalLook.current.ground)) {
        val open = test
        val reading = topic
        if (open != null) {
            TestPage(open, results, onClose = { test = null })
            return@Box
        }
        if (care) {
            CarePage(onClose = { care = false })
            return@Box
        }
        Box(Modifier.fillMaxSize().under(under).background(LocalLook.current.ground)) {
            pages.SaveableStateProvider(if (looks) "Look" else reading?.name ?: tab.name) {
                when {
                    looks -> LookPage(taste)
                    reading != null -> TopicPage(phone, reading)
                    tab == Tab.Phone -> PhonePage(overview, crash) { topic = it }
                    tab == Tab.Devices -> DevicesPage(phone) { test = Test.Controller }
                    else -> TestsPage(results, clear = { care = true }) { test = it }
                }
            }
        }
        val inset = WindowInsets.safeDrawing.asPaddingValues()
        // Keeps the clock and the icons of the system readable while the page scrolls under them.
        val ground = LocalLook.current.ground
        Box(Modifier.fillMaxWidth().height(inset.calculateTopPadding()).background(Brush.verticalGradient(listOf(ground.copy(alpha = 0.85f), ground.copy(alpha = 0f)))))
        if (looks || reading != null) {
            Box(Modifier.padding(inset).padding(12.dp)) {
                RoundButton(R.drawable.ic_arrow_left, "Back", under) { if (looks) looks = false else topic = null }
            }
        } else {
            if (tab == Tab.Phone) {
                Row(Modifier.align(Alignment.TopEnd).padding(inset).padding(12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    RoundButton(R.drawable.ic_palette, "Look", under) { looks = true }
                    ShareButton(phone, results, overview, under)
                }
            }
            Bar(tab, under, Modifier.align(Alignment.BottomCenter).padding(inset).padding(12.dp)) { tab = it }
        }
    }
}

@Composable
private fun Bar(now: Tab, under: Under, modifier: Modifier, choose: (Tab) -> Unit) {
    val look = LocalLook.current
    Frosted(under, CircleShape, modifier) {
        Row(Modifier.padding(5.dp), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            Tab.entries.forEach { tab ->
                val chosen = tab == now
                Column(
                    Modifier.clip(CircleShape).background(if (chosen) look.chosen else look.chosen.copy(alpha = 0f))
                        .clickable(role = Role.Tab) { choose(tab) }.widthIn(min = 92.dp).padding(horizontal = 14.dp, vertical = 7.dp)
                        .semantics { selected = chosen },
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Glyph(tab.icon, if (chosen) look.accent else look.ink2)
                    Text(tab.title, style = MaterialTheme.typography.labelMedium, color = if (chosen) look.ink else look.ink2, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            }
        }
    }
}

@Composable
private fun ShareButton(phone: Phone, results: Results, overview: Overview?, under: Under) {
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    RoundButton(R.drawable.ic_share_2, "Share the report", under) {
        val now = overview ?: return@RoundButton
        scope.launch {
            val done = results.all.toMap()
            val text = withContext(Dispatchers.IO) {
                Report.text(DateFormat.getDateTimeInstance().format(Date()), BuildConfig.VERSION_NAME, now, Topic.entries.map { it to phone.read(it) }, phone.devices(), done)
            }
            share(context, "mobidiag: ${now.name}", text)
        }
    }
}

fun share(context: Context, subject: String, text: String) {
    val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_SUBJECT, subject).putExtra(Intent.EXTRA_TEXT, text)
    context.startActivity(Intent.createChooser(send, subject))
}

/** A page that scrolls under the bars. On wide displays the column stays readable. */
@Composable
fun Page(title: String, subtitle: String? = null, back: Boolean = false, content: LazyListScope.() -> Unit) {
    val inset = WindowInsets.safeDrawing.asPaddingValues()
    val look = LocalLook.current
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
        LazyColumn(
            Modifier.widthIn(max = 720.dp).fillMaxSize(),
            contentPadding = PaddingValues(
                start = 16.dp,
                end = 16.dp,
                top = inset.calculateTopPadding() + if (back) 72.dp else 20.dp,
                bottom = inset.calculateBottomPadding() + if (back) 24.dp else 100.dp,
            ),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item {
                Column(Modifier.padding(start = 4.dp, end = if (back) 0.dp else 116.dp, bottom = 6.dp)) {
                    Text(title, style = MaterialTheme.typography.headlineLarge, color = look.ink, modifier = Modifier.semantics { heading() })
                    if (subtitle != null) Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = look.ink2)
                }
            }
            content()
        }
    }
}
