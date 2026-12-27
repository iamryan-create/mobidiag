package io.github.iamryan_create.mobidiag

import io.github.iamryan_create.mobidiag.probe.Device

/** Everything as plain text, to send or keep. It holds no serial number, IMEI, address or phone number. */
object Report {
    fun text(
        date: String,
        version: String,
        overview: Overview,
        topics: List<Pair<Topic, List<Group>>>,
        devices: List<Device>,
        results: Map<Test, Boolean>,
    ): String = buildString {
        appendLine(overview.name)
        appendLine(overview.system)
        appendLine("mobidiag $version, $date")
        section("Checks")
        overview.findings.forEach { appendLine("[${it.level.name.lowercase()}] ${it.title}. ${it.detail}") }
        if (results.isNotEmpty()) {
            section("Tests done by hand")
            results.toSortedMap().forEach { (test, passed) -> appendLine("${test.title}: ${if (passed) "works" else "has a problem"}") }
        }
        topics.forEach { (topic, groups) ->
            section(topic.title)
            groups.forEach { group(it) }
        }
        if (devices.isNotEmpty()) {
            section("Connected devices")
            devices.forEach { group(it.group.copy(title = it.name)) }
        }
    }

    private fun StringBuilder.section(title: String) {
        appendLine()
        appendLine(title.uppercase())
    }

    private fun StringBuilder.group(group: Group) {
        group.title?.let { appendLine("- $it") }
        group.facts.forEach { appendLine("  ${it.label}: ${it.value}") }
    }
}
