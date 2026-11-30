package br.ufg.towerai

import androidx.compose.foundation.layout.Column
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import java.time.Instant

class AcousticControlsTest {
    @get:Rule val compose = createComposeRule()

    @Test
    fun duplicateNamesRequireSelectionAndCancellationDoesNotConfirm() {
        val expires = Instant.now().plusSeconds(30)
        val prompt = VoicePrompt("1", TurnToken("turn", 3), 9, "AMBIGUOUS",
            listOf(RoomMember("member000001", "Ana Lima", false), RoomMember("member000002", "Ana Lima", true)),
            expires)
        val replies = mutableListOf<Pair<String?, Boolean>>()
        val visible = mutableStateOf<VoicePrompt?>(prompt)
        compose.setContent {
            visible.value?.let { VoicePromptDialog(it) { target, choice -> replies += target to choice; visible.value = null } }
        }
        compose.onNodeWithText("Confirmar destino").assertIsNotEnabled()
        compose.onNodeWithText("Ana Lima · 000002").performClick()
        compose.onNodeWithText("Confirmar destino").performClick()
        compose.runOnIdle { visible.value = prompt.copy(id = "2", reason = "END", candidates = emptyList()) }
        compose.onNodeWithText("Finalizar a reunião?").assertIsDisplayed()
        compose.onNodeWithText("Voltar").performClick()
        compose.runOnIdle { assertEquals(listOf("member000002" to true, null to false), replies) }
    }

    @Test
    fun coordinatorPanelDistinguishesAlertUnknownAndWaiting() {
        val quality = mutableStateOf(CaptureQuality("POSSIBLE_CAPTURE_FAILURE", 2, 3, Instant.now().plusSeconds(5)))
        compose.setContent { Column { CaptureStatus(quality.value) } }
        compose.onNodeWithText("Possível falha de captação. Verifique o microfone do orador.").assertIsDisplayed()
        compose.runOnIdle { quality.value = quality.value.copy(condition = "AWAITING_SPEAKER") }
        compose.onNodeWithText("Captação · aguardando orador").assertIsDisplayed()
        compose.runOnIdle { quality.value = quality.value.copy(condition = "UNKNOWN") }
        compose.onNodeWithText("Captação · sinais insuficientes ou vencidos").assertIsDisplayed()
    }
}
