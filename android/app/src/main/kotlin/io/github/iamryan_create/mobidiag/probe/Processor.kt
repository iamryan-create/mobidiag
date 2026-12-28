package io.github.iamryan_create.mobidiag.probe

import android.os.Build
import io.github.iamryan_create.mobidiag.Group
import io.github.iamryan_create.mobidiag.attempt
import io.github.iamryan_create.mobidiag.clock
import io.github.iamryan_create.mobidiag.facts
import java.io.File

/** Cores that are the same: phones have two to four kinds, from the fastest to the most frugal. */
data class Cluster(val name: String, val cores: List<Int>, val lowest: Long?, val highest: Long?, val governor: String?)

object Processor {
    private const val ROOT = "/sys/devices/system/cpu"

    fun read(): List<Group> {
        val clusters = clusters()
        val info = attempt { File("/proc/cpuinfo").readText() }.orEmpty()
        val features = features(info)
        return buildList {
            add(
                facts {
                    add("Model", name())
                    add("Maker's code", code().takeIf { it != name() })
                    add("Cores", Runtime.getRuntime().availableProcessors())
                    add("Architecture", Build.SUPPORTED_ABIS.firstOrNull())
                    add("Also runs", Build.SUPPORTED_ABIS.drop(1).joinToString())
                    yes("32-bit apps", Build.SUPPORTED_32_BIT_ABIS.isNotEmpty())
                },
            )
            clusters.forEach { cluster ->
                add(
                    facts("${cluster.cores.size} × ${cluster.name}") {
                        add("Cores", span(cluster.cores))
                        add("Highest clock", cluster.highest?.clock())
                        add("Lowest clock", cluster.lowest?.clock())
                        add("Governor", cluster.governor)
                    },
                )
            }
            if (features.isNotEmpty()) {
                add(
                    facts("Instructions") {
                        known.forEach { (flag, meaning) -> if (flag in features) add(flag.uppercase(), meaning) }
                        add("All of them", features.joinToString(" "))
                    },
                )
            }
        }
    }

    /** The clock of each core right now, in kilohertz. */
    fun clocks(): List<Long?> = (0 until count()).map { number("$ROOT/cpu$it/cpufreq/scaling_cur_freq") }

    fun highest(): List<Long?> = (0 until count()).map { number("$ROOT/cpu$it/cpufreq/cpuinfo_max_freq") }

    fun code(): String = when {
        Build.VERSION.SDK_INT >= 31 && Build.SOC_MODEL != Build.UNKNOWN -> Build.SOC_MODEL
        else -> properties["ro.soc.model"] ?: properties["ro.board.platform"] ?: Build.HARDWARE
    }

    fun maker(): String = when {
        Build.VERSION.SDK_INT >= 31 && Build.SOC_MANUFACTURER != Build.UNKNOWN -> Build.SOC_MANUFACTURER
        else -> properties["ro.soc.manufacturer"].orEmpty()
    }.let { if (it == "QTI") "Qualcomm" else it }

    fun name(): String = ChipNames.of(code()) ?: listOf(maker(), code()).filter { it.isNotEmpty() }.joinToString(" ")

    private fun count(): Int =
        attempt { File(ROOT).list { _, name -> name.matches(Regex("cpu\\d+")) }?.size }?.takeIf { it > 0 }
            ?: Runtime.getRuntime().availableProcessors()

    private fun clusters(): List<Cluster> {
        val parts = attempt { parts(File("/proc/cpuinfo").readText()) }.orEmpty()
        return group((0 until count()).map { core ->
            val id = attempt { File("$ROOT/cpu$core/regs/identification/midr_el1").readText().trim() }
            val part = id?.removePrefix("0x")?.toLongOrNull(16)?.let { ((it shr 24) and 0xff).toInt() to ((it shr 4) and 0xfff).toInt() }
            Cluster(
                name = (part ?: parts[core])?.let { (maker, model) -> coreName(maker, model) } ?: "Core",
                cores = listOf(core),
                lowest = number("$ROOT/cpu$core/cpufreq/cpuinfo_min_freq"),
                highest = number("$ROOT/cpu$core/cpufreq/cpuinfo_max_freq"),
                governor = attempt { File("$ROOT/cpu$core/cpufreq/scaling_governor").readText().trim() },
            )
        })
    }

    fun group(cores: List<Cluster>): List<Cluster> =
        cores.groupBy { it.copy(cores = emptyList()) }
            .map { (kind, same) -> kind.copy(cores = same.flatMap { it.cores }) }
            .sortedByDescending { it.highest ?: 0 }

    fun coreName(maker: Int, model: Int): String =
        CoreNames.of(maker, model) ?: "Core 0x%02x/0x%03x".format(maker, model)

    /** Implementer and part of each core, from /proc/cpuinfo. */
    fun parts(info: String): Map<Int, Pair<Int, Int>> {
        val found = mutableMapOf<Int, Pair<Int, Int>>()
        var core = -1
        var maker = 0
        for (line in info.lines()) {
            val (key, value) = line.split(":", limit = 2).map(String::trim).takeIf { it.size == 2 } ?: continue
            when (key) {
                "processor" -> core = value.toIntOrNull() ?: core
                "CPU implementer" -> maker = attempt { Integer.decode(value) } ?: 0
                "CPU part" -> attempt { Integer.decode(value) }?.let { found[core] = maker to it }
            }
        }
        return found
    }

    fun features(info: String): List<String> =
        info.lines().firstOrNull { it.startsWith("Features") || it.startsWith("flags") }
            ?.substringAfter(":")?.trim()?.split(" ")?.filter { it.isNotEmpty() }.orEmpty()

    /** "0–3, 7" */
    fun span(cores: List<Int>): String {
        val runs = mutableListOf<IntRange>()
        for (core in cores.sorted()) {
            val last = runs.lastOrNull()
            if (last != null && core == last.last + 1) runs[runs.lastIndex] = last.first..core else runs += core..core
        }
        return runs.joinToString { if (it.first == it.last) "${it.first}" else "${it.first}–${it.last}" }
    }

    private fun number(path: String): Long? = attempt { File(path).readText().trim().toLong() }?.takeIf { it > 0 }

    private val known = listOf(
        "aes" to "Encryption in hardware",
        "sha2" to "SHA-2 in hardware",
        "asimddp" to "Dot product, for machine learning",
        "i8mm" to "Matrix product, for machine learning",
        "bf16" to "Half precision for machine learning",
        "sve" to "Long vectors",
        "sve2" to "Long vectors, second version",
        "sme" to "Matrix engine",
        "sme2" to "Matrix engine, second version",
        "paca" to "Pointer authentication, against attacks",
        "bti" to "Branch targets, against attacks",
        "mte" to "Memory tagging, against attacks",
    )
}
