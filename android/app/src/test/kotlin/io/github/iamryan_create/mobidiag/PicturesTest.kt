package io.github.iamryan_create.mobidiag

import android.app.Application
import android.graphics.Bitmap
import android.hardware.Sensor
import android.hardware.SensorManager
import android.hardware.display.DisplayManager
import android.os.Looper
import android.os.PowerManager
import android.os.VibrationAttributes
import android.os.Vibrator
import android.view.Display
import android.view.KeyEvent
import android.view.MotionEvent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.test.core.app.ApplicationProvider
import io.github.iamryan_create.mobidiag.ui.App
import io.github.iamryan_create.mobidiag.ui.AppTheme
import io.github.iamryan_create.mobidiag.ui.ControllerPanes
import io.github.iamryan_create.mobidiag.ui.Gamepad
import io.github.iamryan_create.mobidiag.ui.Tab
import io.github.iamryan_create.mobidiag.ui.Accent
import io.github.iamryan_create.mobidiag.ui.Ground
import io.github.iamryan_create.mobidiag.ui.Look
import io.github.iamryan_create.mobidiag.ui.Taste
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.shadows.SensorEventBuilder
import org.robolectric.shadows.ShadowPowerManager
import org.robolectric.shadows.ShadowSensor
import org.robolectric.annotation.Config
import org.robolectric.util.ReflectionHelpers
import java.io.File

/** Opens every page. The pictures land in build/pictures. */
@RunWith(RobolectricTestRunner::class)
@Config(qualifiers = "w411dp-h891dp-xhdpi")
class PicturesTest {
    @get:Rule val compose = createComposeRule()
    private val context = ApplicationProvider.getApplicationContext<Application>()

    private fun show(name: String, dark: Boolean = true, tab: Tab = Tab.Phone, topic: Topic? = null, test: io.github.iamryan_create.mobidiag.Test? = null, phone: Phone = SamplePhone, crash: String? = null, accent: Accent = Accent.Mono, look: Boolean = false) {
        compose.setContent { AppTheme(if (dark) Ground.Black else Ground.White, accent) { App(phone, Results(context), Taste(context), crash, tab, topic, test, look) } }
        settle()
        shoot(name)
    }

    /** Data is read away from the main thread, where the clock of the test does not reach. */
    private fun settle(times: Int = 8) = repeat(times) {
        Thread.sleep(40)
        compose.mainClock.advanceTimeBy(if (times > 8) 1000 else 100)
        shadowOf(Looper.getMainLooper()).idle()
    }

    private fun shoot(name: String) {
        val file = File("build/pictures/$name.png").apply { parentFile!!.mkdirs() }
        file.outputStream().use { compose.onRoot().captureToImage().asAndroidBitmap().compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    @Test fun phone() = show("phone")
    @Test fun phoneLight() = show("phone-light", dark = false)
    @Test fun phoneRed() = show("phone-red", accent = Accent.Red)
    @Test fun phoneBlueLight() = show("phone-blue-light", dark = false, accent = Accent.Blue)
    @Test fun batteryRed() = show("battery-red", topic = Topic.Battery, accent = Accent.Red)

    @Test fun lookIsChosenAndKept() {
        val taste = Taste(context)
        compose.setContent { AppTheme(taste.ground, taste.accent) { App(SamplePhone, Results(context), taste, lookAtStart = true) } }
        settle()
        compose.onNodeWithText("Black").performClick()
        compose.onNodeWithText("Red").performClick()
        settle()
        shoot("look")
        check(Taste(context).run { ground == Ground.Black && accent == Accent.Red })
        compose.onNodeWithText("White").performClick()
        settle()
        shoot("look-light")
    }

    /** WCAG asks 4.5 : 1 for text. */
    @Test fun everyColourCanBeRead() {
        fun Color.over(other: Color) = (maxOf(luminance(), other.luminance()) + 0.05f) / (minOf(luminance(), other.luminance()) + 0.05f)
        for (accent in Accent.entries) for (look in listOf(Look(true, accent.onBlack), Look(false, accent.onWhite))) {
            val texts = listOf(look.accent to look.pane, look.accentInk to look.accent, look.ink3 to look.pane, look.good to look.pane, look.warning to look.pane, look.critical to look.pane)
            texts.forEach { (text, ground) -> check(text.over(ground) >= 4.5f) { "${accent.title} dark=${look.dark}: ${text.over(ground)}" } }
        }
    }

    @Test fun processor() = show("processor", topic = Topic.Processor)
    @Test fun graphics() = show("graphics", dark = false, topic = Topic.Graphics)
    @Test fun battery() = show("battery", topic = Topic.Battery)
    @Test fun devices() = show("devices", tab = Tab.Devices)
    @Test fun tests() = show("tests", tab = Tab.Tests)
    @Test @Config(qualifiers = "w320dp-h568dp-xhdpi", fontScale = 1.5f) fun small() = show("small")

    @Test fun everyTest() {
        var now by androidx.compose.runtime.mutableStateOf(io.github.iamryan_create.mobidiag.Test.Touch)
        val results = Results(context)
        compose.setContent {
            AppTheme { androidx.compose.runtime.key(now) { App(SamplePhone, results, Taste(context), null, Tab.Tests, null, now) } }
        }
        for (test in io.github.iamryan_create.mobidiag.Test.entries) {
            now = test
            settle()
            shoot("test-${test.name.lowercase()}")
        }
    }

    /** The real readers, on Robolectric's bare device: nothing may crash where nothing is there. */
    @Test fun bareDevice() {
        val phone = ThisPhone(context)
        phone.overview(complete = true)
        Topic.entries.forEach { phone.read(it) }
        phone.devices()
        show("bare", phone = phone)
    }

    @Test @Config(sdk = [26]) fun oldestAndroid() {
        val phone = ThisPhone(context)
        phone.overview(complete = true)
        Topic.entries.forEach { phone.read(it) }
        show("oldest", phone = phone)
    }

    @Test fun controller() {
        Pad.start(controller = true)
        Pad.axes.putAll(mapOf(MotionEvent.AXIS_X to 0.42f, MotionEvent.AXIS_Y to -0.61f, MotionEvent.AXIS_Z to 0.02f, MotionEvent.AXIS_RZ to 0.01f, MotionEvent.AXIS_BRAKE to 0.7f))
        Pad.seen.addAll(listOf(KeyEvent.KEYCODE_BUTTON_A, KeyEvent.KEYCODE_BUTTON_Y, KeyEvent.KEYCODE_BUTTON_L1))
        Pad.pressed.add(KeyEvent.KEYCODE_BUTTON_Y)
        val pad = Gamepad("DualSense Wireless Controller", 0x054c, MotionEvent.AXIS_Z to MotionEvent.AXIS_RZ, listOf("Left trigger" to listOf(MotionEvent.AXIS_BRAKE), "Right trigger" to listOf(MotionEvent.AXIS_GAS))) {}
        compose.setContent { AppTheme(Ground.Black) { Column(Modifier.fillMaxSize().background(Color.Black).padding(16.dp), Arrangement.spacedBy(12.dp)) { ControllerPanes(pad) } } }
        compose.onNodeWithText("Measure the drift").performClick()
        compose.mainClock.advanceTimeBy(4000)
        settle()
        shoot("controller")
        compose.onNodeWithText("No drift worth noticing").assertExists()
        compose.onNodeWithText("Triangle").assertExists()
        Pad.stop()
    }

    @Test fun sensors() {
        val manager = shadowOf(context.getSystemService(SensorManager::class.java))
        val sensor = ShadowSensor.newInstance(Sensor.TYPE_ACCELEROMETER)
        manager.addSensor(sensor)
        show("sensors", test = io.github.iamryan_create.mobidiag.Test.Sensors)
        for (x in listOf(0f, 4f)) manager.sendSensorEventToListeners(SensorEventBuilder.newBuilder().setSensor(sensor).setValues(floatArrayOf(x, 9.8f, 0f)).build())
        settle()
        shoot("sensors")
        compose.onNodeWithContentDescription("It reacts").assertExists()
    }

    /** Without a purpose Android may drop them in silence. */
    @Test fun vibrationsAreAlarms() {
        val vibrator = shadowOf(context.getSystemService(Vibrator::class.java))
        vibrator.setHasVibrator(true)
        show("vibration", test = io.github.iamryan_create.mobidiag.Test.Vibration)
        for (button in listOf("One long pulse", "Three pulses")) {
            compose.onNodeWithText(button).performClick()
            check(vibrator.isVibrating)
            check((vibrator.vibrationAttributesFromLastVibration as VibrationAttributes).usage == VibrationAttributes.USAGE_ALARM)
        }
    }

    @Test fun proximity() {
        val manager = shadowOf(context.getSystemService(SensorManager::class.java))
        val sensor = ShadowSensor.newInstance(Sensor.TYPE_PROXIMITY)
        ReflectionHelpers.setField(sensor, "mName", "Sample proximity")
        ReflectionHelpers.setField(sensor, "mVendor", "Sample")
        shadowOf(sensor).setMaximumRange(5f)
        manager.addSensor(sensor)
        shadowOf(context.getSystemService(PowerManager::class.java)).setIsWakeLockLevelSupported(PowerManager.PROXIMITY_SCREEN_OFF_WAKE_LOCK, true)
        show("proximity", test = io.github.iamryan_create.mobidiag.Test.Proximity)
        fun send(distance: Float) {
            manager.sendSensorEventToListeners(SensorEventBuilder.newBuilder().setSensor(sensor).setValues(floatArrayOf(distance)).build())
            settle()
        }
        send(5f)
        compose.onNodeWithText("Far").assertExists()
        compose.onNodeWithContentDescription("It reacts").assertDoesNotExist()
        send(0f)
        compose.onNodeWithText("Near").assertExists()
        compose.onNodeWithContentDescription("It reacts").assertExists()

        val display = shadowOf(context.getSystemService(DisplayManager::class.java).getDisplay(Display.DEFAULT_DISPLAY))
        compose.onNodeWithText("Start").performClick()
        settle()
        check(ShadowPowerManager.getLatestWakeLock()!!.isHeld)
        display.setState(Display.STATE_OFF)
        settle()
        display.setState(Display.STATE_ON)
        settle()
        compose.onNodeWithText("The display went dark: the sensor works.").assertExists()
        check(!ShadowPowerManager.getLatestWakeLock().isHeld)
        shoot("proximity")
        compose.onNodeWithText("Start").performClick()
        settle(30)
        compose.onNodeWithText("The display stayed on.", substring = true).assertExists()
        check(!ShadowPowerManager.getLatestWakeLock().isHeld)
    }

    @Test fun crashIsShownOnce() {
        val before = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { _, _ -> }
        Crashes.watch(context)
        Thread { error("boom") }.apply { start(); join() }
        Thread.setDefaultUncaughtExceptionHandler(before)
        val crash = Crashes.take(context)
        check("boom" in crash!!)
        check(Crashes.take(context) == null)
        show("crash", crash = crash)
    }

    @Test fun answersAreKept() {
        show("before", tab = Tab.Tests, test = io.github.iamryan_create.mobidiag.Test.Vibration)
        compose.onNodeWithText("Works").performClick()
        settle()
        compose.onNodeWithText("Forget the results").performScrollTo()
        shoot("answered")
        check(Results(context).all[io.github.iamryan_create.mobidiag.Test.Vibration] == true)
    }
}
