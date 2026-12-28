package io.github.iamryan_create.mobidiag.probe

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.cert.X509Certificate

/** What the security chip saw when the phone started. */
data class Boot(val locked: Boolean, val state: Int, val level: Int)

object Attestation {
    private const val ALIAS = "attestation"
    private const val EXTENSION = "1.3.6.1.4.1.11129.2.1.17"
    private const val ROOT_OF_TRUST = 704

    /** Takes about a second, for the chip has to make a key. The key is thrown away. */
    fun ask(): Boot? {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        try {
            val spec = KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_SIGN)
                .setDigests(KeyProperties.DIGEST_SHA256)
                .setAttestationChallenge("mobidiag".toByteArray())
                .build()
            KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore").run {
                initialize(spec)
                generateKeyPair()
            }
            val certificate = store.getCertificateChain(ALIAS)?.firstOrNull() as? X509Certificate ?: return null
            return parse(certificate.getExtensionValue(EXTENSION) ?: return null)
        } finally {
            store.deleteEntry(ALIAS)
        }
    }

    /**
     * The extension is an octet string with a sequence: version, level, KeyMint version, its level, challenge,
     * unique id, list enforced by the software, list enforced by the chip. The root of trust is number 704 of the last.
     */
    fun parse(extension: ByteArray): Boot? {
        val fields = Der(Der(extension).next().content).next().children()
        val chip = fields.getOrNull(7) ?: return null
        val root = chip.children().firstOrNull { it.tag == ROOT_OF_TRUST } ?: return null
        val trust = Der(root.content).next().children()
        return Boot(
            locked = trust[1].content[0].toInt() != 0,
            state = trust[2].content[0].toInt(),
            level = fields[1].content[0].toInt(),
        )
    }

    fun state(code: Int): String = when (code) {
        0 -> "The maker's own system, untouched"
        1 -> "Another system, signed with its own key"
        2 -> "Not checked"
        else -> "Failed"
    }

    fun chip(level: Int): String = when (level) {
        1 -> "Trusted part of the processor"
        2 -> "Separate security chip (StrongBox)"
        else -> "Software only"
    }
}

/** Enough of DER to walk through a certificate's extension. */
internal class Der(private val bytes: ByteArray) {
    private var at = 0

    class Value(val tag: Int, val content: ByteArray) {
        fun children(): List<Value> = Der(content).let { reader -> buildList { while (reader.more) add(reader.next()) } }
    }

    val more get() = at < bytes.size

    fun next(): Value {
        var tag = byte() and 0x1f
        if (tag == 0x1f) {
            tag = 0
            do {
                val part = byte()
                tag = (tag shl 7) or (part and 0x7f)
            } while (part and 0x80 != 0)
        }
        var size = byte()
        if (size and 0x80 != 0) {
            var left = size and 0x7f
            size = 0
            while (left-- > 0) size = (size shl 8) or byte()
        }
        require(size >= 0 && size <= bytes.size - at) { "broken DER" }
        return Value(tag, bytes.copyOfRange(at, at + size)).also { at += size }
    }

    private fun byte() = bytes[at++].toInt() and 0xff
}
