package io.github.iamryan_create.mobidiag.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import io.github.iamryan_create.mobidiag.BuildConfig
import io.github.iamryan_create.mobidiag.Fact
import io.github.iamryan_create.mobidiag.Finding
import io.github.iamryan_create.mobidiag.Group
import io.github.iamryan_create.mobidiag.Level
import io.github.iamryan_create.mobidiag.Overview
import io.github.iamryan_create.mobidiag.Phone
import io.github.iamryan_create.mobidiag.R
import io.github.iamryan_create.mobidiag.Results
import io.github.iamryan_create.mobidiag.Test
import io.github.iamryan_create.mobidiag.Topic
import io.github.iamryan_create.mobidiag.attempt
import io.github.iamryan_create.mobidiag.clock
import io.github.iamryan_create.mobidiag.memory
import io.github.iamryan_create.mobidiag.short
import io.github.iamryan_create.mobidiag.storage

@Composable
fun PhonePage(overview: Overview?, crash: String?, open: (Topic) -> Unit) {
    Page(overview?.name ?: "mobidiag", overview?.system ?: "Reading the phone…") {
        if (overview == null) return@Page
        if (crash != null) item { Crash(crash) }
        item { Tiles(overview) }
        item { Findings(overview.findings, overview.checking) }
        item {
            Pane(padding = PaddingValues(vertical = 6.dp)) {
                Topic.entries.forEachIndexed { index, topic ->
                    if (index > 0) Line(Modifier.padding(start = 54.dp, end = 18.dp))
                    Entry(topic.title, overview.summaries[topic], topic.icon) { open(topic) }
                }
            }
        }
        item { About() }
    }
}

/** Side by side, or one under the other when the text is too large for that. */
@Composable
private fun Tiles(overview: Overview) {
    val look = LocalLook.current
    val battery = overview.battery.percent
    BoxWithConstraints {
        val tight = maxWidth / LocalDensity.current.fontScale < 300.dp
        val tiles: @Composable (Modifier) -> Unit = { place ->
            Tile("Battery", "$battery%", battery / 100f, if (battery <= 15) look.critical else look.accent, place)
            Tile("Storage", "${overview.storage.free.storage()} free", overview.storage.share, if (overview.storage.share >= 0.88f) look.warning else look.accent, place)
            Tile("Memory", "${overview.memory.free.memory()} free", overview.memory.share, look.accent, place)
        }
        if (tight) Column(verticalArrangement = Arrangement.spacedBy(10.dp)) { tiles(Modifier.fillMaxWidth()) }
        else Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) { tiles(Modifier.weight(1f)) }
    }
}

@Composable
private fun Crash(trace: String) {
    val context = LocalContext.current
    Pane(title = "mobidiag closed by mistake last time", icon = R.drawable.ic_triangle_alert) {
        Text("Send the details to whoever makes the app. They hold the phone's model and where the code stopped.", style = MaterialTheme.typography.bodyMedium, color = LocalLook.current.ink2)
        Pill("Send the details", Modifier.padding(top = 12.dp), R.drawable.ic_share_2) { share(context, "mobidiag: error", trace) }
    }
}

@Composable
private fun About() {
    val look = LocalLook.current
    val browser = LocalUriHandler.current
    Pane(title = "mobidiag ${BuildConfig.VERSION_NAME}") {
        Text(
            "Free software under the GPL, version 3 or later. It never uses the network: what it reads stays on this phone until you share it.",
            style = MaterialTheme.typography.bodyMedium,
            color = look.ink2,
        )
        Text("Icons by Lucide (ISC). Font: Instrument Sans (OFL). Names of processor cores from util-linux.", style = MaterialTheme.typography.bodySmall, color = look.ink3, modifier = Modifier.padding(top = 8.dp))
        if (BuildConfig.BUILD_TYPE == "nightly") Text("This is a test build: things may be wrong or missing.", style = MaterialTheme.typography.bodySmall, color = look.ink3, modifier = Modifier.padding(top = 8.dp))
        Pill("Report a problem", Modifier.fillMaxWidth().padding(top = 12.dp)) { attempt { browser.openUri("https://github.com/iamryan-create/mobidiag/issues") } }
        Pill("Source code", Modifier.fillMaxWidth().padding(top = 8.dp)) { attempt { browser.openUri("https://github.com/iamryan-create/mobidiag/tree/main/android") } }
    }
}

@Composable
private fun Tile(title: String, value: String, share: Float, colour: androidx.compose.ui.graphics.Color, modifier: Modifier) {
    val look = LocalLook.current
    Column(modifier.glass().padding(horizontal = 12.dp, vertical = 14.dp)) {
        Text(title, style = MaterialTheme.typography.bodySmall, color = look.ink2, maxLines = 1)
        Text(value, style = MaterialTheme.typography.labelLarge, color = look.ink, maxLines = 1, overflow = TextOverflow.Ellipsis)
        Meter(share, Modifier.padding(top = 10.dp), colour)
    }
}

@Composable
private fun Findings(all: List<Finding>, checking: Boolean) {
    val look = LocalLook.current
    val serious = all.count { it.level >= Level.Warning }
    Pane(title = if (serious == 0) "Everything looks fine" else if (serious == 1) "One thing needs attention" else "$serious things need attention") {
        all.forEach { finding ->
            Row(Modifier.padding(vertical = 7.dp)) {
                Glyph(levelIcon(finding.level), look.of(finding.level), Modifier.padding(end = 12.dp, top = 1.dp), description = finding.level.name)
                Column {
                    Text(finding.title, style = MaterialTheme.typography.bodyLarge, color = look.ink)
                    Text(finding.detail, style = MaterialTheme.typography.bodySmall, color = look.ink2)
                }
            }
        }
        if (checking) Text("Asking the security chip…", style = MaterialTheme.typography.bodySmall, color = look.ink3, modifier = Modifier.padding(top = 4.dp))
    }
}

@Composable
private fun Entry(title: String, value: String?, icon: Int, trailing: @Composable () -> Unit = { Glyph(R.drawable.ic_chevron_right, LocalLook.current.ink3, size = 18.dp) }, onClick: () -> Unit) {
    val look = LocalLook.current
    Row(
        Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = onClick).padding(horizontal = 18.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Glyph(icon, look.accent, Modifier.padding(end = 14.dp))
        Column(Modifier.weight(1f).padding(end = 10.dp)) {
            Text(title, style = MaterialTheme.typography.bodyLarge, color = look.ink)
            if (!value.isNullOrEmpty()) Text(value, style = MaterialTheme.typography.bodySmall, color = look.ink2)
        }
        trailing()
    }
}

@Composable
fun Line(modifier: Modifier = Modifier) = Box(modifier.fillMaxWidth().height(1.dp).background(LocalLook.current.line))

@Composable
fun TopicPage(phone: Phone, topic: Topic) {
    val groups = live(if (topic == Topic.Battery) 2000 else 15_000, topic) { phone.read(topic) }
    Page(topic.title, back = true) {
        if (groups == null) {
            item { Text("Reading…", color = LocalLook.current.ink2, modifier = Modifier.padding(4.dp)) }
            return@Page
        }
        if (topic == Topic.Battery) item { Power(phone) }
        if (topic == Topic.Processor) item { Clocks(phone) }
        items(groups) { GroupPane(it) }
    }
}

@Composable
fun GroupPane(group: Group, icon: Int? = null, more: @Composable () -> Unit = {}) {
    Pane(title = group.title, icon = icon) {
        SelectionContainer {
            Column {
                group.facts.forEachIndexed { index, fact ->
                    if (index > 0) Line()
                    FactRow(fact)
                }
            }
        }
        more()
    }
}

/** Short values stand beside their label, long ones under it. */
@Composable
private fun FactRow(fact: Fact) {
    val look = LocalLook.current
    Column(Modifier.padding(vertical = 9.dp)) {
        if (fact.value.length + fact.label.length <= 38) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(fact.label, style = MaterialTheme.typography.bodyMedium, color = look.ink2, modifier = Modifier.weight(1f).padding(end = 12.dp))
                Text(fact.value, style = MaterialTheme.typography.bodyMedium, color = look.ink, textAlign = TextAlign.End)
            }
        } else {
            Text(fact.label, style = MaterialTheme.typography.bodySmall, color = look.ink2)
            Text(fact.value, style = MaterialTheme.typography.bodyMedium, color = look.ink)
        }
        if (fact.note != null) Text(fact.note, style = MaterialTheme.typography.bodySmall, color = look.ink3)
    }
}

@Composable
private fun Clocks(phone: Phone) {
    val highest = remember(phone) { phone.highestClocks() }
    val now = live(1000, phone) { phone.clocks() } ?: return
    if (now.all { it == null }) return
    val look = LocalLook.current
    Pane(title = "Clock of each core, live", icon = R.drawable.ic_activity) {
        now.forEachIndexed { core, clock ->
            val top = highest.getOrNull(core)
            Row(Modifier.padding(vertical = 5.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("$core", style = MaterialTheme.typography.bodySmall, color = look.ink2, modifier = Modifier.weight(0.1f))
                Meter(if (clock != null && top != null) clock.toFloat() / top else 0f, Modifier.weight(0.62f))
                Text(clock?.clock() ?: "Asleep", style = MaterialTheme.typography.bodySmall, color = look.ink, textAlign = TextAlign.End, modifier = Modifier.weight(0.28f))
            }
        }
    }
}

/** Tells a weak cable or charger from a good one. */
@Composable
private fun Power(phone: Phone) {
    val past = remember { mutableStateListOf<Float>() }
    val state = live(1000, phone) { phone.battery() }
    androidx.compose.runtime.LaunchedEffect(state) {
        state?.watts?.let {
            past += it.toFloat()
            if (past.size > 60) past.removeAt(0)
        }
    }
    val watts = state?.watts ?: return
    val look = LocalLook.current
    Pane(title = "Power, live", icon = R.drawable.ic_activity) {
        Row(verticalAlignment = Alignment.Bottom, modifier = Modifier.padding(bottom = 10.dp)) {
            Text("${kotlin.math.abs(watts).short(2)} W", style = MaterialTheme.typography.headlineLarge, color = look.ink)
            Text(if (watts > 0) "into the battery" else "out of the battery", style = MaterialTheme.typography.bodyMedium, color = look.ink2, modifier = Modifier.padding(start = 10.dp, bottom = 5.dp))
        }
        Plot(past.map { kotlin.math.abs(it) })
        Text("The last minute. Try another cable or charger and compare.", style = MaterialTheme.typography.bodySmall, color = look.ink3, modifier = Modifier.padding(top = 8.dp))
    }
}

@Composable
fun DevicesPage(phone: Phone, testController: () -> Unit) {
    val devices = live(2000, phone) { phone.devices() }
    Page("Devices", "What is connected to this phone now") {
        if (devices == null) return@Page
        if (devices.isEmpty()) {
            item {
                Pane(title = "Nothing is connected", icon = R.drawable.ic_plug) {
                    Text(
                        "Connect a controller, headphones, a drive, a keyboard, a display or anything else by USB or Bluetooth. It appears here by itself.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = LocalLook.current.ink2,
                    )
                }
            }
        }
        items(devices) { device ->
            GroupPane(device.group.copy(title = device.name), device.icon) {
                if (device.controller) Pill("Test it", Modifier.padding(top = 10.dp), R.drawable.ic_gamepad_2, onClick = testController)
            }
        }
    }
}

@Composable
fun TestsPage(results: Results, clear: () -> Unit, open: (Test) -> Unit) {
    val look = LocalLook.current
    Page("Tests", "You are the judge: each test asks what you saw or heard") {
        item {
            Pane(padding = PaddingValues(vertical = 6.dp)) {
                Test.entries.forEachIndexed { index, test ->
                    if (index > 0) Line(Modifier.padding(start = 54.dp, end = 18.dp))
                    val result = results.all[test]
                    Entry(
                        test.title,
                        test.hint,
                        test.icon,
                        trailing = {
                            when (result) {
                                null -> Glyph(R.drawable.ic_chevron_right, look.ink3, size = 18.dp)
                                true -> Glyph(R.drawable.ic_circle_check, look.good, description = "Works")
                                false -> Glyph(R.drawable.ic_octagon_alert, look.critical, description = "Has a problem")
                            }
                        },
                    ) { open(test) }
                }
            }
        }
        if (results.all.isNotEmpty()) item { Pill("Forget the results") { results.clear() } }
        item {
            Pane(padding = PaddingValues(vertical = 6.dp)) {
                Entry("Clear the speaker", "Pushes out water and dust. Use it rarely", R.drawable.ic_droplets, onClick = clear)
            }
        }
    }
}
