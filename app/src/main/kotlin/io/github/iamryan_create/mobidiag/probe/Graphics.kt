package io.github.iamryan_create.mobidiag.probe

import android.content.Context
import android.content.pm.PackageManager
import android.opengl.EGL14
import android.opengl.EGLConfig
import android.opengl.GLES20
import android.opengl.GLES30
import io.github.iamryan_create.mobidiag.Group
import io.github.iamryan_create.mobidiag.attempt
import io.github.iamryan_create.mobidiag.facts
import java.io.File

/** What the driver of the graphics processor says about itself. */
data class Gpu(
    val renderer: String,
    val vendor: String,
    val version: String,
    val shading: String,
    val extensions: List<String>,
    val texture: Int,
    val samples: Int,
)

object Graphics {
    val gpu: Gpu? by lazy { attempt(::ask) }

    fun read(context: Context): List<Group> = buildList {
        val gpu = gpu
        add(
            facts {
                add("Model", gpu?.let { name(it.renderer) })
                add("Family", gpu?.let { family(it.renderer) })
                add("Maker", gpu?.vendor)
                add("Cores", gpu?.let { cores(it.renderer) })
                add("Highest clock", clock())
            },
        )
        add(
            facts("OpenGL ES") {
                add("Version", gpu?.version?.removePrefix("OpenGL ES ")?.substringBefore(" "))
                add("Driver", gpu?.version?.removePrefix("OpenGL ES ")?.substringAfter(" ", ""))
                add("Shading language", gpu?.shading?.substringAfterLast("ES "))
                add("Largest texture", gpu?.texture?.takeIf { it > 0 }?.let { "$it × $it" })
                add("Antialiasing", gpu?.samples?.takeIf { it > 0 }?.let { "up to $it×" })
                add("Compressed textures", gpu?.let { compression(it.extensions) }?.joinToString())
                add("Extensions", gpu?.extensions?.size)
            },
        )
        val features = context.packageManager.systemAvailableFeatures.associate { it.name to it.version }
        add(
            facts("Vulkan") {
                val version = features[PackageManager.FEATURE_VULKAN_HARDWARE_VERSION]
                add("Version", version?.let(::vulkan) ?: "Not supported")
                add("Level", features[PackageManager.FEATURE_VULKAN_HARDWARE_LEVEL])
                yes("Compute", if (version == null) null else PackageManager.FEATURE_VULKAN_HARDWARE_COMPUTE in features)
                add("Conformance", features["android.software.vulkan.deqp.level"]?.let(::conformance))
                yes("OpenGL through Vulkan (ANGLE)", gpu?.renderer?.startsWith("ANGLE"))
            },
        )
    }

    /** "Adreno (TM) 740" is an Adreno 740; ANGLE puts the real name between brackets. */
    fun name(renderer: String): String {
        val inner = if (renderer.startsWith("ANGLE")) {
            Regex("(Adreno \\(TM\\) \\w+|Mali-\\w+( \\w+)?|Immortalis-\\w+|Xclipse \\w+|PowerVR [\\w ]+)").find(renderer)?.value
        } else {
            null
        }
        return (inner ?: renderer).replace("(TM)", "").replace("ARM ", "").replace(Regex("\\s+"), " ").trim()
    }

    /** Arm's drivers end the name with the number of cores: "Mali-G715 MC7". */
    fun cores(renderer: String): Int? = Regex("\\bMC(\\d+)\\b").find(renderer)?.groupValues?.get(1)?.toInt()

    fun family(renderer: String): String? = listOf(
        "Adreno" to "Adreno, by Qualcomm",
        "Immortalis" to "Immortalis, the Mali with ray tracing, by Arm",
        "Mali" to "Mali, by Arm",
        "Xclipse" to "Xclipse, by Samsung with AMD",
        "PowerVR" to "PowerVR, by Imagination",
        "Maleoon" to "Maleoon, by HiSilicon",
        "Tegra" to "Tegra, by NVIDIA",
    ).firstOrNull { renderer.contains(it.first, ignoreCase = true) }?.second

    fun vulkan(version: Int): String = "${version shr 22}.${(version shr 12) and 0x3ff}.${version and 0xfff}"

    /** The date of the tests that the driver passes, packed as year, month and day. */
    fun conformance(level: Int): String = "%04d-%02d-%02d".format(level shr 16, (level shr 8) and 0xff, level and 0xff)

    private fun compression(extensions: List<String>): List<String> = listOf(
        "ASTC" to "texture_compression_astc",
        "ASTC HDR" to "texture_compression_astc_hdr",
        "S3TC" to "texture_compression_s3tc",
        "BPTC" to "texture_compression_bptc",
        "PVRTC" to "texture_compression_pvrtc",
    ).filter { (_, key) -> extensions.any { key in it } }.map { it.first } + "ETC2"

    /** Only some phones let apps read it. */
    private fun clock(): String? {
        val adreno = attempt { File("/sys/class/kgsl/kgsl-3d0/max_gpuclk").readText().trim().toLong() }
        return adreno?.takeIf { it > 0 }?.let { "${it / 1_000_000} MHz" }
    }

    private fun ask(): Gpu? {
        val display = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY)
        if (!EGL14.eglInitialize(display, IntArray(1), 0, IntArray(1), 0)) return null
        val configs = arrayOfNulls<EGLConfig>(1)
        val wanted = intArrayOf(EGL14.EGL_RENDERABLE_TYPE, EGL14.EGL_OPENGL_ES2_BIT, EGL14.EGL_SURFACE_TYPE, EGL14.EGL_PBUFFER_BIT, EGL14.EGL_NONE)
        if (!EGL14.eglChooseConfig(display, wanted, 0, configs, 0, 1, IntArray(1), 0) || configs[0] == null) return null
        val context = listOf(3, 2).firstNotNullOfOrNull { version ->
            val attributes = intArrayOf(EGL14.EGL_CONTEXT_CLIENT_VERSION, version, EGL14.EGL_NONE)
            EGL14.eglCreateContext(display, configs[0], EGL14.EGL_NO_CONTEXT, attributes, 0)?.takeIf { it != EGL14.EGL_NO_CONTEXT }
        } ?: return null
        val surface = EGL14.eglCreatePbufferSurface(display, configs[0], intArrayOf(EGL14.EGL_WIDTH, 1, EGL14.EGL_HEIGHT, 1, EGL14.EGL_NONE), 0)
        try {
            if (!EGL14.eglMakeCurrent(display, surface, surface, context)) return null
            fun text(name: Int) = GLES20.glGetString(name).orEmpty()
            fun number(name: Int) = IntArray(1).also { GLES20.glGetIntegerv(name, it, 0) }[0]
            return Gpu(
                renderer = text(GLES20.GL_RENDERER),
                vendor = text(GLES20.GL_VENDOR),
                version = text(GLES20.GL_VERSION),
                shading = text(GLES20.GL_SHADING_LANGUAGE_VERSION),
                extensions = text(GLES20.GL_EXTENSIONS).split(" ").filter { it.isNotEmpty() },
                texture = number(GLES20.GL_MAX_TEXTURE_SIZE),
                samples = number(GLES30.GL_MAX_SAMPLES),
            )
        } finally {
            EGL14.eglMakeCurrent(display, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT)
            EGL14.eglDestroySurface(display, surface)
            EGL14.eglDestroyContext(display, context)
        }
    }
}
