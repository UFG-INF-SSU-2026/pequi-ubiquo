package br.ufg.towerai

import android.Manifest
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Rule
import org.junit.Test

class ProfileFlowTest {
    @get:Rule
    val compose = createEmptyComposeRule()

    @Before
    fun prepareMicrophoneAndClearEntry() {
        val test = InstrumentationRegistry.getInstrumentation()
        test.targetContext.deleteSharedPreferences("room_access")
        test.uiAutomation.grantRuntimePermission(test.targetContext.packageName, Manifest.permission.RECORD_AUDIO)
    }

    @Test
    fun opensWithoutAProfileAndKeepsNoticeAcknowledgment() {
        val identity = DeviceIdentity.loadOrCreate()
        ActivityScenario.launch(MainActivity::class.java).use {
            compose.onNodeWithText("Criar").assertIsDisplayed()
            compose.onNodeWithText("Conectar").assertIsDisplayed()
            compose.onNodeWithText("Nome").assertDoesNotExist()
            compose.onNodeWithText("Sobrenome").assertDoesNotExist()
            compose.onNodeWithText("Criar").performClick()
            compose.onNodeWithText("Ciência de captação").assertIsDisplayed()
            compose.onNodeWithText("Estou ciente").performScrollTo().performClick()
            compose.waitUntil(5_000) {
                compose.onAllNodesWithText("Ciência de captação").fetchSemanticsNodes().isEmpty()
            }
            compose.onNodeWithText("Microfone autorizado").assertIsDisplayed()
        }
        ActivityScenario.launch(MainActivity::class.java).use {
            compose.onNodeWithText("Conectar").performClick()
            compose.onNodeWithText("Ciência de captação").assertDoesNotExist()
            compose.onNodeWithText("Microfone autorizado").assertIsDisplayed()
            compose.onNodeWithText("Código da sala").performScrollTo().assertIsDisplayed()
        }
        val retained = DeviceIdentity.loadOrCreate()
        assertArrayEquals(identity.certificate.publicKey.encoded, retained.certificate.publicKey.encoded)
        assertNull(retained.privateKey.encoded)
    }
}
