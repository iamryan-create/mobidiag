package io.github.iamryan_create.mobidiag.steam

import android.Manifest
import android.annotation.SuppressLint
import android.app.PendingIntent
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.hardware.usb.UsbConstants
import android.hardware.usb.UsbDevice
import android.hardware.usb.UsbDeviceConnection
import android.hardware.usb.UsbEndpoint
import android.hardware.usb.UsbInterface
import android.hardware.usb.UsbManager
import android.os.Build
import io.github.iamryan_create.mobidiag.attempt
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.delay
import kotlinx.coroutines.runInterruptible
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import java.util.UUID

/** A Steam Controller that this app reads by itself, because Android sees only a mouse and a keyboard in it. */
abstract class SteamLink(val model: SteamModel, val wireless: Boolean) {
    private val lock = Any()
    private val reader = SteamReader(model)
    private val fresh = linkedSetOf<Int>()
    private var news = false

    @Volatile var lost = false
        protected set

    /** What there is to show since the last call, or nothing. A short press between two calls is not missed. */
    fun news(): News? = synchronized(lock) {
        if (!news) return null
        news = false
        News(reader.pressed, fresh.toSet(), reader.axes.toMap(), reader.battery).also { fresh.clear() }
    }

    class News(val pressed: Set<Int>, val seen: Set<Int>, val axes: Map<Int, Float>, val battery: Pair<Int, Boolean>?)

    protected fun take(report: ByteArray): Boolean = synchronized(lock) {
        reader.read(report).also {
            if (it) fresh += reader.pressed
            news = news || it
        }
    }

    protected fun takePiece(piece: ByteArray) {
        synchronized(lock) { reader.segment(piece) }?.let(::take)
    }

    /** Sends an order; for the second model it does not include the number of the report. */
    abstract suspend fun order(order: ByteArray)

    protected abstract suspend fun output(report: ByteArray)

    abstract suspend fun close()

    /** Keeps the controller from turning back into a mouse, which the second model does after a few seconds. */
    suspend fun hold() {
        while (!lost) {
            SteamOrders.begin(model).forEach { order(it) }
            delay(3000)
        }
    }

    suspend fun vibrate() = when (model) {
        SteamModel.First -> listOf(false, true).forEach { order(SteamOrders.tick(it)) }
        SteamModel.Second -> {
            repeat(12) {
                output(SteamOrders.rumble(0xc000))
                delay(40)
            }
            output(SteamOrders.rumble(0))
        }
    }
}

/** Over a cable, or through the receiver of the controller. */
class SteamUsb private constructor(model: SteamModel, receiver: Boolean, private val connection: UsbDeviceConnection, private val parts: List<Part>) :
    SteamLink(model, receiver) {
    private class Part(val face: UsbInterface, val input: UsbEndpoint, val output: UsbEndpoint?)

    @Volatile private var open = true

    /** The interface that turned out to be the controller. A receiver has one for each of its controllers. */
    @Volatile private var speaker: Part? = null
    private val threads = parts.map { part -> Thread { listen(part) }.apply { isDaemon = true; start() } }

    private fun listen(part: Part) {
        val buffer = ByteArray(part.input.maxPacketSize.coerceAtLeast(64))
        while (open) {
            val size = connection.bulkTransfer(part.input, buffer, buffer.size, 500)
            // Silence and a pulled cable look the same here; which it was, the list of devices tells.
            if (size > 0 && take(buffer.copyOf(size))) speaker = part else if (size < 0) Thread.sleep(5)
        }
    }

    fun gone(manager: UsbManager, device: UsbDevice) {
        if (device.deviceName !in manager.deviceList) lost = true
    }

    override suspend fun order(order: ByteArray) = withContext(Dispatchers.IO) {
        val number = if (model == SteamModel.Second) 1 else 0
        val report = if (number == 0) order.copyOf(64) else byteArrayOf(1) + order.copyOf(63)
        targets().forEach { send(FEATURE, number, it.face.id, report) }
    }

    /** Until the controller has said something, all are asked; the mouse and the keyboard among them refuse. */
    private fun targets() = listOfNotNull(speaker).ifEmpty { parts }

    override suspend fun output(report: ByteArray): Unit = withContext(Dispatchers.IO) {
        targets().forEach { part ->
            if (part.output != null) connection.bulkTransfer(part.output, report, report.size, 200) else send(OUTPUT, report[0].toInt() and 0xff, part.face.id, report)
        }
    }

    private fun send(kind: Int, number: Int, face: Int, report: ByteArray): Boolean {
        // The radio of the first model answers with an error while it is busy, and wants to be asked again.
        repeat(if (wireless) 10 else 3) {
            if (!open) return false
            if (connection.controlTransfer(UsbConstants.USB_TYPE_CLASS or 1, 9, (kind shl 8) or number, face, report, report.size, 200) >= 0) return true
            Thread.sleep(2)
        }
        return false
    }

    override suspend fun close(): Unit = withContext(Dispatchers.IO) {
        if (!lost) SteamOrders.end(model).forEach { order(it) }
        open = false
        runInterruptible { threads.forEach { it.join(1500) } }
        parts.forEach { connection.releaseInterface(it.face) }
        connection.close()
    }

    companion object {
        private const val OUTPUT = 2
        private const val FEATURE = 3

        fun find(manager: UsbManager): UsbDevice? = attempt { manager.deviceList }.orEmpty().values.firstOrNull { SteamModel.of(it.vendorId, it.productId) != null }

        /** Android itself asks the user. The answer is looked up later with [UsbManager.hasPermission]. */
        fun ask(context: Context, manager: UsbManager, device: UsbDevice) {
            val answer = Intent("${context.packageName}.USB").setPackage(context.packageName)
            val flags = if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0
            manager.requestPermission(device, PendingIntent.getBroadcast(context, 0, answer, flags))
        }

        fun open(manager: UsbManager, device: UsbDevice): SteamUsb? {
            val model = SteamModel.of(device.vendorId, device.productId) ?: return null
            val connection = attempt { manager.openDevice(device) } ?: return null
            // The mouse and the keyboard are taken as well, or the pointer would move during the test.
            val faces = (0 until device.interfaceCount).map(device::getInterface).filter { it.interfaceClass == UsbConstants.USB_CLASS_HID }
            val parts = faces.mapNotNull { face ->
                val ends = (0 until face.endpointCount).map(face::getEndpoint)
                val input = ends.firstOrNull { it.direction == UsbConstants.USB_DIR_IN } ?: return@mapNotNull null
                if (connection.claimInterface(face, true)) Part(face, input, ends.firstOrNull { it.direction == UsbConstants.USB_DIR_OUT }) else null
            }
            if (parts.isEmpty()) {
                connection.close()
                return null
            }
            return SteamUsb(model, SteamModel.receiver(device.productId), connection, parts)
        }
    }
}

/** Over Bluetooth, through the service that Valve added beside the mouse and the keyboard. */
@SuppressLint("MissingPermission") // asked for before a controller can be found
class SteamBluetooth private constructor(model: SteamModel) : SteamLink(model, true) {
    private lateinit var gatt: BluetoothGatt
    private val ready = CompletableDeferred<Boolean>()
    private val turn = Mutex()
    private var written = CompletableDeferred<Unit>()
    private var input: BluetoothGattCharacteristic? = null
    private var tried = false

    private val answers = object : BluetoothGattCallback() {
        override fun onConnectionStateChange(gatt: BluetoothGatt, status: Int, state: Int) {
            if (state == BluetoothProfile.STATE_CONNECTED) {
                gatt.discoverServices()
            } else if (state == BluetoothProfile.STATE_DISCONNECTED) {
                lost = true
                ready.complete(false)
                written.complete(Unit)
            }
        }

        override fun onServicesDiscovered(gatt: BluetoothGatt, status: Int) {
            val service = gatt.getService(SERVICE)
            input = service?.let { (if (model == SteamModel.First) FIRST_INPUT else SECOND_INPUT).firstNotNullOfOrNull { (id, _) -> service.getCharacteristic(id) } }
            when {
                input == null -> ready.complete(false)
                // Its reports are longer than what Bluetooth LE carries unless told otherwise.
                model == SteamModel.Second && gatt.requestMtu(517) -> Unit
                else -> notifications(gatt)
            }
        }

        override fun onMtuChanged(gatt: BluetoothGatt, mtu: Int, status: Int) = notifications(gatt)

        override fun onDescriptorWrite(gatt: BluetoothGatt, descriptor: BluetoothGattDescriptor, status: Int) {
            // The first attempt can fail while the connection is still being encrypted.
            if (status == BluetoothGatt.GATT_SUCCESS || tried) ready.complete(status == BluetoothGatt.GATT_SUCCESS) else {
                tried = true
                notifications(gatt)
            }
        }

        override fun onCharacteristicWrite(gatt: BluetoothGatt, characteristic: BluetoothGattCharacteristic, status: Int) {
            written.complete(Unit)
        }

        @Deprecated("Android 13 has another, which calls this one")
        override fun onCharacteristicChanged(gatt: BluetoothGatt, characteristic: BluetoothGattCharacteristic) {
            @Suppress("DEPRECATION") val value = characteristic.value ?: return
            if (model == SteamModel.First) return takePiece(value)
            SECOND_INPUT[characteristic.uuid]?.let { take(byteArrayOf(it.toByte()) + value) }
        }
    }

    @Suppress("DEPRECATION")
    private fun notifications(gatt: BluetoothGatt) {
        val input = input ?: return
        val descriptor = input.getDescriptor(NOTIFY)
        gatt.setCharacteristicNotification(input, true)
        descriptor?.value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
        if (descriptor == null || !gatt.writeDescriptor(descriptor)) ready.complete(false)
    }

    override suspend fun order(order: ByteArray) {
        if (model == SteamModel.First) SteamOrders.pieces(order).forEach { write(ORDERS, it) } else write(ORDERS, order.copyOf(63))
    }

    override suspend fun output(report: ByteArray) = write(outputOf(report[0].toInt() and 0xff), report.copyOfRange(1, report.size))

    /** Bluetooth takes one thing at a time: the next is written when the last was confirmed. */
    @Suppress("DEPRECATION")
    private suspend fun write(id: UUID, value: ByteArray): Unit = turn.withLock {
        val target = gatt.getService(SERVICE)?.getCharacteristic(id)
        if (target != null && !lost) {
            written = CompletableDeferred()
            target.value = value
            if (gatt.writeCharacteristic(target)) withTimeoutOrNull(1000) { written.await() }
        }
    }

    override suspend fun close() {
        if (!lost && ready.isCompleted && ready.await()) SteamOrders.end(model).forEach { order(it) }
        attempt { gatt.disconnect() }
        attempt { gatt.close() }
    }

    companion object {
        private fun valve(part: Int) = UUID.fromString("100F6C%02X-1735-4313-B402-38567131E5F3".format(part))
        private val SERVICE = valve(0x32)
        private val ORDERS = valve(0x34)
        private val NOTIFY = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")
        private val FIRST_INPUT = mapOf(valve(0x33) to 3)

        /** Each kind of report has its own place, and the number of the report is not sent. */
        private val SECOND_INPUT = mapOf(valve(0x7c) to 0x47, valve(0x7a) to 0x45)

        private fun outputOf(number: Int) = valve(number + 0x35)

        fun allowed(context: Context) =
            Build.VERSION.SDK_INT < 31 || context.checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED

        fun model(device: BluetoothDevice): SteamModel? = attempt { SteamModel.of(device.name) }

        /** The Steam Controllers paired with this phone. */
        fun find(context: Context): List<BluetoothDevice> = if (!allowed(context)) emptyList() else attempt {
            context.getSystemService(BluetoothManager::class.java)?.adapter?.takeIf { it.isEnabled }?.bondedDevices?.filter { model(it) != null }
        }.orEmpty()

        suspend fun open(context: Context, device: BluetoothDevice): SteamBluetooth? {
            val link = SteamBluetooth(model(device) ?: return null)
            link.gatt = device.connectGatt(context, false, link.answers, BluetoothDevice.TRANSPORT_LE) ?: return null
            var ok = false
            try {
                // Some phones never say that the longer reports were agreed on: then go on without waiting for it.
                ok = withTimeoutOrNull(6_000) { link.ready.await() } ?: run {
                    link.notifications(link.gatt)
                    withTimeoutOrNull(6_000) { link.ready.await() } ?: false
                }
            } finally {
                if (!ok) withContext(NonCancellable) { link.close() }
            }
            return link.takeIf { ok }
        }
    }
}
