package io.github.iamryan_create.mobidiag

import android.app.Application
import android.graphics.Bitmap
import android.os.Looper
import android.view.KeyEvent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.click
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.unit.dp
import androidx.test.core.app.ApplicationProvider
import io.github.iamryan_create.mobidiag.ui.Accent
import io.github.iamryan_create.mobidiag.ui.AppTheme
import io.github.iamryan_create.mobidiag.ui.Ground
import io.github.iamryan_create.mobidiag.ui.KeyboardPanes
import io.github.iamryan_create.mobidiag.ui.LocalLook
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import java.io.File

@RunWith(RobolectricTestRunner::class)
@Config(qualifiers = "w411dp-h891dp-xhdpi")
class KeyboardTest {
    @get:Rule val compose = createComposeRule()
    private val context = ApplicationProvider.getApplicationContext<Application>()

    @Test fun everyDrawingIsWhole() {
        for (language in Keymap.Language.entries) {
            assertEquals(48, language.plain.length)
            assertEquals(48, language.shifted.length)
            for (size in Keymap.Size.entries) {
                val keys = Keymap.plan(language, size)
                assertEquals("each key once", keys.size, keys.distinctBy { it.code }.size)
                for ((index, a) in keys.withIndex()) for (b in keys.drop(index + 1)) {
                    val apart = a.x + a.width <= b.x + 0.01f || b.x + b.width <= a.x + 0.01f || a.y + a.height <= b.y + 0.01f || b.y + b.height <= a.y + 0.01f
                    assertTrue("$language $size: ${a.code} lies on ${b.code}", apart)
                }
                // Each row of letters is as wide as the others.
                val letters = keys.filter { it.x < Keymap.SIDE - 0.1f }
                for (row in letters.filter { it.height >= 1 }.groupBy { it.y }.values.filter { it.size > 5 }) assertTrue(row.maxOf { it.x + it.width } in 11.9f..15.01f)
            }
        }
        assertEquals(105, Keymap.plan(Keymap.Language.It, Keymap.Size.Full).size)
        assertEquals(104, Keymap.plan(Keymap.Language.Us, Keymap.Size.Full).size)
    }

    @Test fun keysAreNamed() {
        assertEquals("Ò", Keymap.name(39, Keymap.Language.It).uppercase())
        assertEquals("Z", Keymap.name(21, Keymap.Language.De))
        assertEquals("Keypad 5", Keymap.name(76, Keymap.Language.Us))
        assertEquals("F13", Keymap.name(183, Keymap.Language.Us))
        assertEquals("Key 700", Keymap.name(700, Keymap.Language.Us))
        assertEquals(Keymap.Language.Uk, Keymap.Language.of("en", "GB"))
        assertEquals(Keymap.Language.Us, Keymap.Language.of("ja", "JP"))
    }

    @Test fun aKeyThatComesBackTooSoonBounces() {
        val test = KeyTest()
        test.press(30, 1000)
        test.press(30, 1005) // the same press, told twice
        test.release(30, 1060)
        test.press(30, 1160) // a quick finger
        test.release(30, 1200)
        assertTrue(test.bounced.isEmpty())
        test.press(30, 1212)
        assertEquals(mapOf(30 to 1), test.bounced.toMap())
        test.press(31, 1300)
        test.press(32, 1310)
        assertEquals(3, test.most)
        test.letGo()
        assertTrue(test.pressed.isEmpty())
        test.toggle(33)
        assertTrue(33 in test.absent)
        test.release(33, 1400) // only the end of it was told, and it is there after all
        assertTrue(33 in test.tried && 33 !in test.absent)
        test.press(2, 1500)
        assertEquals("the order of the presses is not kept", listOf(2, 30, 31, 32, 33), test.tried.toList())
    }

    private fun event(code: Int, down: Boolean, time: Long, repeat: Int = 0) = KeyEvent(time, time, if (down) KeyEvent.ACTION_DOWN else KeyEvent.ACTION_UP, KeyEvent.KEYCODE_UNKNOWN, repeat, 0, 7, code)

    @Test fun eventsBecomeKeys() {
        Keyboard.start()
        Keyboard.take(event(30, true, 100))
        repeat(5) { Keyboard.take(event(30, true, 600L + it, repeat = it + 1)) }
        assertEquals(listOf(30), Keyboard.test.pressed.toList())
        Keyboard.take(event(30, false, 900))
        assertTrue(Keyboard.test.pressed.isEmpty() && Keyboard.test.bounced.isEmpty())
        Keyboard.take(event(31, true, 1000), fresh = true)
        assertEquals("another keyboard begins anew", listOf(31), Keyboard.test.tried.toList())
        Keyboard.stop()
        assertTrue("nothing is taken when no test is open", !Keyboard.key(event(30, true, 2000)))
    }

    private fun show(name: String, size: Keymap.Size, ground: Ground = Ground.Black): KeyTest {
        val shape = KeyboardLook(context).apply { choose(Keymap.Language.It, size) }
        val test = KeyTest()
        var time = 1000L
        for (code in listOf(1) + (59..67) + (2..10) + (15..23) + (30..37) + listOf(42, 86) + (44..47)) {
            test.press(code, time)
            test.release(code, time + 60)
            time += 100
        }
        test.press(31, time)
        test.release(31, time + 50)
        test.press(31, time + 60)
        test.release(31, time + 90)
        for (code in listOf(17, 30, Keymap.SPACE)) test.press(code, time + 200)
        test.toggle(Keymap.RIGHT_META)
        compose.setContent {
            AppTheme(ground, Accent.Mono) {
                Column(Modifier.fillMaxSize().background(LocalLook.current.ground).verticalScroll(rememberScrollState()).padding(16.dp), Arrangement.spacedBy(12.dp)) {
                    KeyboardPanes("Travel Keyboard", test, shape) {}
                }
            }
        }
        compose.waitForIdle()
        shoot(name)
        return test
    }

    private fun shoot(name: String) {
        shadowOf(Looper.getMainLooper()).idle()
        val file = File("build/pictures/$name.png").apply { parentFile!!.mkdirs() }
        file.outputStream().use { compose.onRoot().captureToImage().asAndroidBitmap().compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    @Test fun compact() {
        val test = show("keyboard", Keymap.Size.Compact)
        compose.onNodeWithText("Some keys write twice").assertExists()
        compose.onNodeWithText("3 at once").assertExists()
        // The last key of the second row is Backspace; touching it says that it is not there.
        compose.onNodeWithContentDescription("Drawing of the keyboard", substring = true).performTouchInput { click(Offset(width * 0.95f, height * 1.6f / 6.1f)) }
        assertTrue(Keymap.BACKSPACE in test.absent)
        compose.onNodeWithText("German").performScrollTo().performClick()
        compose.waitForIdle()
        assertEquals(Keymap.Language.De, KeyboardLook(context).language)
    }

    @Test fun fullOnAPhone() { show("keyboard-full", Keymap.Size.Full, Ground.White) }

    @Test @Config(qualifiers = "w900dp-h700dp-mdpi") fun fullOnATablet() { show("keyboard-tablet", Keymap.Size.Full) }
}
