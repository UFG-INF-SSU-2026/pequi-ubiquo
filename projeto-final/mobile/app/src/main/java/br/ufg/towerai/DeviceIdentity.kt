package br.ufg.towerai

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.spec.ECGenParameterSpec

internal object DeviceIdentity {
    const val ALIAS = "tower-device-tls-identity"
    private const val PROVIDER = "AndroidKeyStore"

    @Synchronized
    fun loadOrCreate(): KeyStore.PrivateKeyEntry {
        val store = KeyStore.getInstance(PROVIDER).apply { load(null) }
        if (!store.containsAlias(ALIAS)) {
            val spec = KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_SIGN)
                .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
                // The CSR hashes in Keystore. Conscrypt signs an already computed digest in TLS.
                .setDigests(KeyProperties.DIGEST_SHA256, KeyProperties.DIGEST_NONE)
                .build()
            KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, PROVIDER).apply {
                initialize(spec)
                generateKeyPair()
            }
        }
        return store.getEntry(ALIAS, null) as KeyStore.PrivateKeyEntry
    }
}
