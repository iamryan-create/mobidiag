package io.github.iamryan_create.mobidiag

import android.annotation.SuppressLint
import android.os.Bundle
import android.view.KeyEvent
import android.view.MotionEvent
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.LaunchedEffect
import androidx.core.view.WindowCompat
import io.github.iamryan_create.mobidiag.ui.App
import io.github.iamryan_create.mobidiag.ui.AppTheme
import io.github.iamryan_create.mobidiag.ui.LocalLook
import io.github.iamryan_create.mobidiag.ui.Taste

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val crash = Crashes.take(applicationContext)
        Crashes.watch(applicationContext)
        val phone = ThisPhone(applicationContext)
        val results = Results(applicationContext)
        val taste = Taste(applicationContext)
        setContent {
            AppTheme(taste.ground, taste.accent) {
                // The clock and the icons of the system follow the background that was chosen, not the system's own.
                val light = !LocalLook.current.dark
                LaunchedEffect(light) {
                    WindowCompat.getInsetsController(window, window.decorView).run {
                        isAppearanceLightStatusBars = light
                        isAppearanceLightNavigationBars = light
                    }
                }
                App(phone, results, taste, crash)
            }
        }
    }

    @SuppressLint("RestrictedApi")
    override fun dispatchKeyEvent(event: KeyEvent): Boolean = Keyboard.key(event) || Pad.key(event) || super.dispatchKeyEvent(event)

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (!hasFocus) Keyboard.letGo()
    }

    override fun dispatchGenericMotionEvent(event: MotionEvent): Boolean = Pad.motion(event) || super.dispatchGenericMotionEvent(event)
}
