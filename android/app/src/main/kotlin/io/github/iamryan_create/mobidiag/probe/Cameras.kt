package io.github.iamryan_create.mobidiag.probe

import android.content.Context
import android.graphics.ImageFormat
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.media.MediaRecorder
import android.os.Build
import android.util.Size
import io.github.iamryan_create.mobidiag.Group
import io.github.iamryan_create.mobidiag.attempt
import io.github.iamryan_create.mobidiag.facts
import io.github.iamryan_create.mobidiag.short
import kotlin.math.hypot
import kotlin.math.roundToInt

/** Nothing here opens a camera, so no permission is needed. */
object Cameras {
    fun read(context: Context): List<Group> {
        val manager = context.getSystemService(CameraManager::class.java)
        val ids = attempt { manager.cameraIdList.toList() }.orEmpty()
        if (ids.isEmpty()) return listOf(facts { add("Cameras", "The phone lists none") })
        return ids.flatMap { id ->
            val camera = attempt { manager.getCameraCharacteristics(id) } ?: return@flatMap emptyList()
            val lenses = if (Build.VERSION.SDK_INT >= 28) camera.physicalCameraIds.toList() else emptyList()
            val side = side(camera)
            listOf(describe(camera, side, lenses.size)) + lenses.mapNotNull { lens ->
                attempt { manager.getCameraCharacteristics(lens) }?.let { describe(it, "$side, ${lens(it) ?: "lens $lens"}", 0) }
            }
        }
    }

    /** "50 MP, 50 MP and 32 MP on the front" would be too long: only the resolutions. */
    fun summary(context: Context): String? {
        val manager = context.getSystemService(CameraManager::class.java)
        return manager.cameraIdList.mapNotNull { largest(manager.getCameraCharacteristics(it)) }.joinToString { "${megapixels(it)} MP" }.ifEmpty { null }
    }

    private fun describe(camera: CameraCharacteristics, title: String, lenses: Int): Group = facts(title) {
        val size = camera[CameraCharacteristics.SENSOR_INFO_PHYSICAL_SIZE]
        add("Photos", largest(camera)?.let { "${megapixels(it)} MP, ${it.width} × ${it.height}" }, "What apps can take. The maker's own app may do more.")
        if (Build.VERSION.SDK_INT >= 31) {
            val whole = camera[CameraCharacteristics.SENSOR_INFO_PIXEL_ARRAY_SIZE_MAXIMUM_RESOLUTION]
            add("Sensor at full resolution", whole?.let { "${megapixels(it)} MP" })
        }
        add("Made of", if (lenses > 1) "$lenses cameras working together" else null)
        add("Aperture", camera[CameraCharacteristics.LENS_INFO_AVAILABLE_APERTURES]?.joinToString { "f/${it.short()}" })
        val focal = camera[CameraCharacteristics.LENS_INFO_AVAILABLE_FOCAL_LENGTHS]
        add("Focal length", focal?.joinToString { "${it.short(2)} mm" })
        if (size != null && focal != null && focal.isNotEmpty()) add("Like, on a film camera", "${equivalent(focal[0], size.width, size.height)} mm")
        add("Sensor size", size?.let { "${it.width.short(2)} × ${it.height.short(2)} mm" })
        val steady = camera[CameraCharacteristics.LENS_INFO_AVAILABLE_OPTICAL_STABILIZATION]
        yes("Optical stabilisation", steady?.any { it != 0 })
        yes("Flash", camera[CameraCharacteristics.FLASH_INFO_AVAILABLE])
        yes("Focuses", camera[CameraCharacteristics.LENS_INFO_MINIMUM_FOCUS_DISTANCE]?.let { it > 0 })
        add("Sensitivity", camera[CameraCharacteristics.SENSOR_INFO_SENSITIVITY_RANGE]?.let { "ISO ${it.lower}–${it.upper}" })
        val video = camera[CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP]?.let { map -> attempt { map.getOutputSizes(MediaRecorder::class.java) } }
        add("Video", video?.maxByOrNull { it.width.toLong() * it.height }?.let { "up to ${it.width} × ${it.height}" })
        add(
            "Control for apps",
            when (camera[CameraCharacteristics.INFO_SUPPORTED_HARDWARE_LEVEL]) {
                0 -> "Limited"
                1 -> "Full"
                2 -> "Legacy"
                3 -> "Full, with RAW"
                4 -> "External"
                else -> null
            },
        )
    }

    private fun side(camera: CameraCharacteristics) = when (camera[CameraCharacteristics.LENS_FACING]) {
        CameraCharacteristics.LENS_FACING_FRONT -> "Front camera"
        CameraCharacteristics.LENS_FACING_BACK -> "Back camera"
        else -> "External camera"
    }

    private fun lens(camera: CameraCharacteristics): String? {
        val size = camera[CameraCharacteristics.SENSOR_INFO_PHYSICAL_SIZE] ?: return null
        val focal = camera[CameraCharacteristics.LENS_INFO_AVAILABLE_FOCAL_LENGTHS]?.firstOrNull() ?: return null
        val same = equivalent(focal, size.width, size.height)
        return "${if (same < 20) "ultra-wide" else if (same < 40) "wide" else "telephoto"} $same mm"
    }

    private fun largest(camera: CameraCharacteristics): Size? {
        val map = camera[CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP] ?: return null
        return map.getOutputSizes(ImageFormat.JPEG)?.maxByOrNull { it.width.toLong() * it.height }
    }

    private fun megapixels(size: Size) = (size.width.toLong() * size.height / 1e6).short()

    /** By the diagonal, against the 43.27 mm of a 24 × 36 mm film. */
    fun equivalent(focal: Float, width: Float, height: Float): Int = (focal * 43.27 / hypot(width.toDouble(), height.toDouble())).roundToInt()
}
