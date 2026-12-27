package io.github.iamryan_create.mobidiag.probe

import android.app.ActivityManager
import android.app.usage.StorageStatsManager
import android.content.Context
import android.os.Environment
import android.os.StatFs
import android.os.storage.StorageManager
import io.github.iamryan_create.mobidiag.Group
import io.github.iamryan_create.mobidiag.attempt
import io.github.iamryan_create.mobidiag.facts
import io.github.iamryan_create.mobidiag.memory
import io.github.iamryan_create.mobidiag.storage
import java.io.File

data class Amount(val total: Long, val free: Long) {
    val used get() = total - free
    val share get() = if (total > 0) (used.toDouble() / total).toFloat().coerceIn(0f, 1f) else 0f
}

object Memory {
    fun ram(context: Context): Amount {
        val info = ActivityManager.MemoryInfo()
        context.getSystemService(ActivityManager::class.java).getMemoryInfo(info)
        return Amount(info.totalMem, info.availMem)
    }

    /** The size on the box: the partitions of the system count too. */
    fun storage(context: Context): Amount {
        val data = StatFs(Environment.getDataDirectory().path)
        val stats = context.getSystemService(StorageStatsManager::class.java)
        val total = attempt { stats.getTotalBytes(StorageManager.UUID_DEFAULT) } ?: data.totalBytes
        return Amount(total, attempt { stats.getFreeBytes(StorageManager.UUID_DEFAULT) } ?: data.availableBytes)
    }

    fun read(context: Context): List<Group> = buildList {
        val ram = ram(context)
        val table = attempt { table(File("/proc/meminfo").readText()) }.orEmpty()
        val activity = context.getSystemService(ActivityManager::class.java)
        add(
            facts("Memory") {
                add("Sold as", "${sold(ram.total)} GB", "The next usual size above what the system can use.")
                add("For the system and apps", ram.total.memory())
                add("Free or quickly freed", ram.free.memory())
                add("Extra compressed memory", table["SwapTotal"]?.takeIf { it > 0 }?.memory())
                add("Of which in use", table["SwapTotal"]?.takeIf { it > 0 }?.let { it - (table["SwapFree"] ?: 0) }?.memory())
                add("Limit for one app", "${activity.memoryClass} MB, large ones ${activity.largeMemoryClass} MB")
                yes("Counts as a low-memory phone", activity.isLowRamDevice)
            },
        )
        val storage = storage(context)
        add(
            facts("Storage") {
                add("Total", storage.total.storage())
                add("Used", storage.used.storage())
                add("Free", storage.free.storage())
                add("Kind", kind())
                add("File system", fileSystem())
            },
        )
        context.getExternalFilesDirs(null).filterNotNull().drop(1).forEachIndexed { index, folder ->
            val card = attempt { StatFs(folder.path) } ?: return@forEachIndexed
            add(
                facts("Card or drive ${index + 1}") {
                    add("Total", card.totalBytes.storage())
                    add("Free", card.availableBytes.storage())
                },
            )
        }
    }

    /** In bytes; the file is in KiB. */
    fun table(text: String): Map<String, Long> =
        Regex("^(\\w+):\\s+(\\d+) kB", RegexOption.MULTILINE).findAll(text)
            .associate { it.groupValues[1] to it.groupValues[2].toLong() * 1024 }

    /** A part of the memory is kept for the hardware, so 8 GB show as 7.2 to 7.7. */
    fun sold(total: Long): Int = listOf(1, 2, 3, 4, 6, 8, 12, 16, 18, 24, 32).firstOrNull { total <= it.toLong() shl 30 }
        ?: (total shr 30).toInt()

    private fun kind(): String? {
        val type = properties["ro.boot.bootdevice"] ?: properties["ro.boot.boot_devices"] ?: return null
        return when {
            "ufs" in type -> "UFS"
            "mmc" in type || "sdhci" in type || "msdc" in type -> "eMMC"
            else -> null
        }
    }

    private fun fileSystem(): String? = attempt {
        File("/proc/mounts").useLines { lines -> lines.map { it.split(" ") }.firstOrNull { it.size > 2 && it[1] == "/data" }?.get(2) }
    }
}
