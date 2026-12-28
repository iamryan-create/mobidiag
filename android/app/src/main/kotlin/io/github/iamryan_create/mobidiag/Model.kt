package io.github.iamryan_create.mobidiag

import java.util.Locale

/** One thing that was read. [note] explains it where the value alone would mislead. */
data class Fact(val label: String, val value: String, val note: String? = null)

/** Facts under one title, such as one camera of several. */
data class Group(val title: String?, val facts: List<Fact>)

enum class Topic(val title: String, val icon: Int) {
    Processor("Processor", R.drawable.ic_cpu),
    Graphics("Graphics", R.drawable.ic_gpu),
    Memory("Memory and storage", R.drawable.ic_memory_stick),
    Battery("Battery", R.drawable.ic_battery_charging),
    Display("Display", R.drawable.ic_monitor),
    Cameras("Cameras", R.drawable.ic_camera),
    Sensors("Sensors", R.drawable.ic_radar),
    Connections("Connections", R.drawable.ic_wifi),
    Sound("Sound", R.drawable.ic_volume_2),
    Security("Security", R.drawable.ic_shield_check),
    System("System", R.drawable.ic_smartphone),
}

enum class Level { Good, Info, Warning, Critical }

data class Finding(val level: Level, val title: String, val detail: String)

/** Collects facts and leaves out those that the phone does not tell. */
class Facts {
    private val list = mutableListOf<Fact>()

    fun add(label: String, value: Any?, note: String? = null) {
        val text = value?.toString()?.trim().orEmpty()
        if (text.isNotEmpty() && text != "unknown") list += Fact(label, text, note)
    }

    fun yes(label: String, value: Boolean?) = add(label, value?.let { if (it) "Yes" else "No" })

    fun group(title: String? = null) = Group(title, list.toList())
}

/** Where a phone fails to answer one question, what was read before it is kept. */
inline fun facts(title: String? = null, fill: Facts.() -> Unit): Group = Facts().apply { attempt { fill() } }.group(title)

/** What a call answers, or nothing where this phone or its version does not support it. */
inline fun <T> attempt(ask: () -> T): T? =
    try {
        ask()
    } catch (_: Exception) {
        null
    } catch (_: LinkageError) {
        null
    }

fun Double.short(digits: Int = 1): String = String.format(Locale.ROOT, "%.${digits}f", this).let {
    if ('.' in it) it.trimEnd('0').trimEnd('.') else it
}

fun Float.short(digits: Int = 1): String = toDouble().short(digits)

/** Memory is counted in powers of two, storage as its makers do in powers of ten. */
fun Long.memory(): String = if (this >= 1L shl 30) "${(this / 1073741824.0).short()} GiB" else "${this shr 20} MiB"

fun Long.storage(): String = if (this >= 1_000_000_000) "${(this / 1e9).short()} GB" else "${this / 1_000_000} MB"

/** From kilohertz. */
fun Long.clock(): String = if (this >= 1_000_000) "${(this / 1e6).short(2)} GHz" else "${this / 1000} MHz"
