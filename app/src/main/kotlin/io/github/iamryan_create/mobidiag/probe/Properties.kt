package io.github.iamryan_create.mobidiag.probe

import io.github.iamryan_create.mobidiag.attempt

/** The system properties that an app may read. */
internal val properties: Map<String, String> by lazy {
    parseProperties(attempt { ProcessBuilder("getprop").start().inputStream.bufferedReader().readText() }.orEmpty())
}

internal fun parseProperties(text: String): Map<String, String> =
    Regex("^\\[([^]]+)]: \\[(.*)]$", RegexOption.MULTILINE).findAll(text)
        .associate { it.groupValues[1] to it.groupValues[2] }.filterValues { it.isNotEmpty() }
