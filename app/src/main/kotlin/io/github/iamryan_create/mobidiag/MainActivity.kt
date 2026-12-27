package io.github.iamryan_create.mobidiag

import android.annotation.SuppressLint
import android.os.Bundle
import android.view.KeyEvent
import android.view.MotionEvent
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import io.github.iamryan_create.mobidiag.ui.App
import io.github.iamryan_create.mobidiag.ui.AppTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val crash = Crashes.take(applicationContext)
        Crashes.watch(applicationContext)
        val phone = ThisPhone(applicationContext)
        val results = Results(applicationContext)
        setContent { AppTheme { App(phone, results, crash) } }
    }

    @SuppressLint("RestrictedApi")
    override fun dispatchKeyEvent(event: KeyEvent): Boolean = Pad.key(event) || super.dispatchKeyEvent(event)

    override fun dispatchGenericMotionEvent(event: MotionEvent): Boolean = Pad.motion(event) || super.dispatchGenericMotionEvent(event)
}
