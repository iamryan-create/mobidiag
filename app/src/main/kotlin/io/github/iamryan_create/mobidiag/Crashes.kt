package io.github.iamryan_create.mobidiag

import android.content.Context
import android.os.Build
import java.io.File

/** Keeps the last crash on the phone, so that the user can send it. Nothing is sent by itself. */
object Crashes {
    private var watching = false

    fun watch(context: Context) {
        if (watching) return
        watching = true
        val before = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { thread, error ->
            attempt { file(context).writeText(describe(error)) }
            before?.uncaughtException(thread, error)
        }
    }

    /** The last crash, once. */
    fun take(context: Context): String? = attempt {
        file(context).takeIf(File::exists)?.let { file -> file.readText().also { file.delete() } }
    }

    private fun describe(error: Throwable) =
        "mobidiag ${BuildConfig.VERSION_NAME}, ${Build.MANUFACTURER} ${Build.MODEL}, Android ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})\n${error.stackTraceToString()}"

    private fun file(context: Context) = File(context.filesDir, "crash.txt")
}
