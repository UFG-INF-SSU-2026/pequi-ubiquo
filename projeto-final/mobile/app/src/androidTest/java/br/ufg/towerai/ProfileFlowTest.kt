package br.ufg.towerai

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import java.security.KeyStore
import java.security.Signature

class ProfileFlowTest {
    @get:Rule
    val compose = createEmptyComposeRule()

    @Before
    fun clearProfile() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        context.deleteSharedPreferences(ProfileStore.FILE)
    }

    @Test
    fun profileIsRequiredAndSurvivesReopeningWithTheSameKeystoreKey() {
        val publicKey = ActivityScenario.launch(MainActivity::class.java).use {
            compose.onNodeWithTag("saveProfile").assertIsNotEnabled()
            compose.onNodeWithText("Preparar microfone").assertDoesNotExist()
            compose.onNodeWithTag("givenName").performTextInput("Maria Eduarda")
            compose.onNodeWithTag("saveProfile").assertIsNotEnabled()
            compose.onNodeWithTag("familyName").performScrollTo().performTextInput("Oliveira Costa")
            compose.onNodeWithTag("saveProfile").performScrollTo().performClick()
            compose.onNodeWithText("Maria Eduarda Oliveira Costa").performScrollTo().assertIsDisplayed()
            awaitDeviceKey().certificate.publicKey.encoded
        }
        ActivityScenario.launch(MainActivity::class.java).use {
            compose.onNodeWithText("Maria Eduarda Oliveira Costa").assertIsDisplayed()
            compose.onNodeWithTag("saveProfile").assertDoesNotExist()
            val retained = awaitDeviceKey()
            assertArrayEquals(publicKey, retained.certificate.publicKey.encoded)
            assertNull(retained.privateKey.encoded)
            Signature.getInstance("SHA256withECDSA").apply {
                initSign(retained.privateKey)
                update("tower-ta04".toByteArray())
                val signature = sign()
                initVerify(retained.certificate.publicKey)
                update("tower-ta04".toByteArray())
                check(verify(signature))
            }
        }
    }

    private fun awaitDeviceKey(): KeyStore.PrivateKeyEntry {
        val store = KeyStore.getInstance("AndroidKeyStore")
        compose.waitUntil(5_000) {
            store.load(null)
            store.containsAlias(DeviceIdentity.ALIAS)
        }
        return store.getEntry(DeviceIdentity.ALIAS, null) as KeyStore.PrivateKeyEntry
    }
}
