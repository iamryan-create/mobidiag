package io.github.iamryan_create.mobidiag.probe

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorManager
import io.github.iamryan_create.mobidiag.Group
import io.github.iamryan_create.mobidiag.facts
import io.github.iamryan_create.mobidiag.short

object Sensors {
    private val expected = listOf(
        Sensor.TYPE_ACCELEROMETER to "Accelerometer",
        Sensor.TYPE_GYROSCOPE to "Gyroscope",
        Sensor.TYPE_MAGNETIC_FIELD to "Compass",
        Sensor.TYPE_PROXIMITY to "Proximity",
        Sensor.TYPE_LIGHT to "Light",
        Sensor.TYPE_PRESSURE to "Barometer",
        Sensor.TYPE_STEP_COUNTER to "Step counter",
        Sensor.TYPE_HEART_RATE to "Heart rate",
        Sensor.TYPE_RELATIVE_HUMIDITY to "Humidity",
        Sensor.TYPE_AMBIENT_TEMPERATURE to "Air temperature",
        Sensor.TYPE_HINGE_ANGLE to "Hinge angle",
    )

    fun read(context: Context): List<Group> {
        val manager = context.getSystemService(SensorManager::class.java)
        val all = manager.getSensorList(Sensor.TYPE_ALL)
        return listOf(
            facts("The usual ones") {
                expected.forEach { (type, name) -> add(name, manager.getDefaultSensor(type)?.let { chip(it) } ?: "Not there") }
            },
            facts("All ${all.size} that the phone lists") {
                all.sortedBy { it.name.lowercase() }.forEach { sensor ->
                    add(sensor.name, sensor.vendor, "Up to ${sensor.maximumRange.short(2)}, in steps of ${sensor.resolution.short(5)}, ${sensor.power.short(3)} mA")
                }
            },
        )
    }

    fun summary(context: Context): String =
        "${context.getSystemService(SensorManager::class.java).getSensorList(Sensor.TYPE_ALL).size} sensors"

    /** Names carry the chip: "lsm6dsv Accelerometer Non-wakeup" is an LSM6DSV. */
    private fun chip(sensor: Sensor): String = "${sensor.name.trim()}, ${sensor.vendor.trim()}"
}
