package io.github.iamryan_create.mobidiag.probe

import android.content.Context
import android.hardware.input.InputManager
import android.hardware.usb.UsbConstants
import android.hardware.usb.UsbDevice
import android.hardware.usb.UsbManager
import android.media.AudioDeviceInfo
import android.media.AudioManager
import android.os.Build
import android.view.Display
import android.view.InputDevice
import android.view.MotionEvent
import io.github.iamryan_create.mobidiag.Group
import io.github.iamryan_create.mobidiag.R
import io.github.iamryan_create.mobidiag.Test
import io.github.iamryan_create.mobidiag.attempt
import io.github.iamryan_create.mobidiag.facts
import io.github.iamryan_create.mobidiag.steam.SteamModel
import kotlin.math.roundToInt

/** Something separate that is connected to the phone now. */
data class Device(val name: String, val kind: String, val icon: Int, val group: Group, val test: Test? = null)

object Attached {
    fun read(context: Context): List<Device> {
        val usb = usb(context)
        val inputs = inputs(context)
        // Without Steam a Steam Controller is a mouse and a keyboard at once: it is shown once, by its own name.
        val steam = if (usb.any { it.test == Test.Controller }) emptyList() else inputs.filter { it.name in steamNames }.distinctBy { it.name }
        return steam + inputs.filter { it.name !in steamNames } + sounds(context) + displays(context) + usb
    }

    private val steamNames = SteamModel.entries.map { it.title }

    fun controllers(): List<InputDevice> = InputDevice.getDeviceIds().toList().mapNotNull(InputDevice::getDevice).filter(::isController)

    fun isController(device: InputDevice): Boolean =
        !device.isVirtual && !isOfTheSystem(device.name) && (device.supportsSource(InputDevice.SOURCE_GAMEPAD) || device.supportsSource(InputDevice.SOURCE_JOYSTICK))

    fun keyboards(): List<InputDevice> = InputDevice.getDeviceIds().toList().mapNotNull(InputDevice::getDevice).filter(::isKeyboard)

    /** Touchscreens that know gestures say that they have letters too, so it has to be a separate device. */
    fun isKeyboard(device: InputDevice): Boolean =
        !device.isVirtual && !isOfTheSystem(device.name) && device.keyboardType == InputDevice.KEYBOARD_TYPE_ALPHABETIC &&
            (if (Build.VERSION.SDK_INT >= 29) device.isExternal else device.vendorId != 0) &&
            !isController(device) && SteamModel.of(device.vendorId, device.productId) == null

    /** Phones make such devices for themselves, for example "uinput-xiaomi", and say that they are gamepads. */
    fun isOfTheSystem(name: String): Boolean = name.startsWith("uinput", ignoreCase = true)

    private fun inputs(context: Context): List<Device> =
        context.getSystemService(InputManager::class.java).inputDeviceIds.toList().mapNotNull(InputDevice::getDevice).filter {
            !it.isVirtual && !isOfTheSystem(it.name) && (if (Build.VERSION.SDK_INT >= 29) it.isExternal else isController(it))
        }.map { device ->
            val steam = SteamModel.of(device.vendorId, device.productId)
            val controller = steam != null || isController(device)
            val kind = when {
                controller -> "Controller"
                device.supportsSource(InputDevice.SOURCE_MOUSE) -> "Mouse"
                device.supportsSource(InputDevice.SOURCE_STYLUS) -> "Stylus"
                isKeyboard(device) -> "Keyboard"
                else -> "Buttons"
            }
            val group = facts {
                add("Kind", kind)
                add("Maker and product", "%04x:%04x".format(device.vendorId, device.productId).takeIf { device.vendorId != 0 })
                if (controller && steam == null) {
                    add("Sticks and triggers", device.motionRanges.map { it.axis }.filter { it in axes }.distinct().joinToString { MotionEvent.axisToString(it).removePrefix("AXIS_") })
                    add("Stick rest zone", device.getMotionRange(MotionEvent.AXIS_X)?.flat?.takeIf { it > 0 }?.let { "${(it * 100).roundToInt()}%" }, "How far a stick may rest from its centre and still count as still.")
                }
                if (Build.VERSION.SDK_INT >= 31) {
                    yes("Vibrates", device.vibratorManager.vibratorIds.isNotEmpty())
                    add("Battery", attempt { device.batteryState }?.takeIf { it.isPresent && !it.capacity.isNaN() }?.let { "${(it.capacity * 100).roundToInt()}%" })
                    yes("Lights", attempt { device.lightsManager.lights.isNotEmpty() })
                }
                add("Number", device.controllerNumber.takeIf { it > 0 })
            }
            val icon = if (controller) R.drawable.ic_gamepad_2 else if (kind == "Keyboard") R.drawable.ic_keyboard else R.drawable.ic_hand
            Device(steam?.title ?: device.name, kind, icon, group, if (controller) Test.Controller else if (kind == "Keyboard") Test.Keyboard else null)
        }

    private fun sounds(context: Context): List<Device> =
        context.getSystemService(AudioManager::class.java).getDevices(AudioManager.GET_DEVICES_INPUTS or AudioManager.GET_DEVICES_OUTPUTS).mapNotNull { device ->
            sound(device.type)?.let { it to device }
        }.groupBy { (kind, device) -> kind to device.productName.toString() }.map { (key, same) ->
            val (kind, name) = key
            val group = facts {
                add("Kind", kind)
                add("Used for", listOfNotNull("listening".takeIf { same.any { it.second.isSink } }, "talking".takeIf { same.any { it.second.isSource } }).joinToString(" and ").replaceFirstChar(Char::uppercase))
                add("Sample rates", same.flatMap { it.second.sampleRates.toList() }.distinct().sorted().joinToString { "${it / 1000.0}".removeSuffix(".0") }.takeIf { it.isNotEmpty() }?.let { "$it kHz" })
                add("Channels", same.flatMap { it.second.channelCounts.toList() }.maxOrNull())
            }
            Device(name.takeIf { it != Build.MODEL } ?: kind, kind, R.drawable.ic_headphones, group)
        }

    private fun sound(type: Int): String? = when (type) {
        AudioDeviceInfo.TYPE_WIRED_HEADSET, AudioDeviceInfo.TYPE_WIRED_HEADPHONES -> "Wired headphones"
        AudioDeviceInfo.TYPE_BLUETOOTH_A2DP, AudioDeviceInfo.TYPE_BLUETOOTH_SCO -> "Bluetooth audio"
        AudioDeviceInfo.TYPE_BLE_HEADSET, AudioDeviceInfo.TYPE_BLE_SPEAKER -> "Bluetooth LE audio"
        AudioDeviceInfo.TYPE_USB_DEVICE, AudioDeviceInfo.TYPE_USB_HEADSET, AudioDeviceInfo.TYPE_USB_ACCESSORY -> "USB audio"
        AudioDeviceInfo.TYPE_HEARING_AID -> "Hearing aid"
        AudioDeviceInfo.TYPE_HDMI, AudioDeviceInfo.TYPE_HDMI_ARC -> "HDMI audio"
        AudioDeviceInfo.TYPE_DOCK -> "Dock"
        else -> null
    }

    private fun displays(context: Context): List<Device> = Screen.displays(context).filter { it.displayId != Display.DEFAULT_DISPLAY }.map {
        Device(it.name, "Display", R.drawable.ic_monitor, Screen.describe(context, it, null))
    }

    private fun usb(context: Context): List<Device> = attempt { context.getSystemService(UsbManager::class.java).deviceList }.orEmpty().values.map { device ->
        val steam = SteamModel.of(device.vendorId, device.productId)
        val kind = if (steam != null) "Controller" else usbKind(classes(device))
        val group = facts {
            add("Kind", kind)
            add("Maker", device.manufacturerName)
            add("Maker and product", "%04x:%04x".format(device.vendorId, device.productId))
            add("USB version it follows", device.version)
            add("Interfaces", device.interfaceCount)
        }
        Device(steam?.title ?: device.productName ?: "USB device", kind, if (steam != null) R.drawable.ic_gamepad_2 else R.drawable.ic_usb, group, Test.Controller.takeIf { steam != null })
    }

    private fun classes(device: UsbDevice) =
        (listOf(device.deviceClass) + (0 until device.interfaceCount).map { device.getInterface(it).interfaceClass }).toSet()

    fun usbKind(classes: Set<Int>): String = when {
        UsbConstants.USB_CLASS_MASS_STORAGE in classes -> "Drive or card reader"
        UsbConstants.USB_CLASS_AUDIO in classes -> "USB audio"
        UsbConstants.USB_CLASS_VIDEO in classes -> "Camera"
        UsbConstants.USB_CLASS_PRINTER in classes -> "Printer"
        UsbConstants.USB_CLASS_STILL_IMAGE in classes -> "Phone or camera"
        UsbConstants.USB_CLASS_HUB in classes -> "Hub"
        UsbConstants.USB_CLASS_HID in classes -> "Keyboard, mouse or controller"
        UsbConstants.USB_CLASS_COMM in classes || UsbConstants.USB_CLASS_CDC_DATA in classes -> "Network or serial adapter"
        else -> "USB device"
    }

    private val axes = setOf(
        MotionEvent.AXIS_X, MotionEvent.AXIS_Y, MotionEvent.AXIS_Z, MotionEvent.AXIS_RZ, MotionEvent.AXIS_RX, MotionEvent.AXIS_RY,
        MotionEvent.AXIS_LTRIGGER, MotionEvent.AXIS_RTRIGGER, MotionEvent.AXIS_BRAKE, MotionEvent.AXIS_GAS, MotionEvent.AXIS_HAT_X, MotionEvent.AXIS_HAT_Y,
    )
}
