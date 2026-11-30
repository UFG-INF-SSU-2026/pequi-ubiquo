package br.ufg.towerai

import androidx.compose.foundation.layout.Column
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class MeetingControlsTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    fun cancelledAndObsoleteSelectionPublishNothing() {
        val calls = mutableListOf<Pair<String, String?>>()
        val view = mutableStateOf(snapshot())
        compose.setContent {
            Column {
                MeetingControls(view.value, "a", true, true, true) { action, _, target ->
                    calls += action to target
                }
            }
        }
        compose.onNodeWithText("Encerrar minha fala").assertDoesNotExist()
        compose.onNodeWithText("Passar a palavra").performClick()
        compose.onNodeWithText("Ana Lima").performClick()
        compose.onNodeWithText("Ninguém / voltar").performClick()
        compose.runOnIdle { assertEquals(emptyList<Pair<String, String?>>(), calls) }

        compose.onNodeWithText("Passar a palavra").performClick()
        compose.onNodeWithText("Ana Lima").performClick()
        compose.runOnIdle { view.value = view.value.copy(version = 8) }
        compose.onNodeWithText("Confirmar destino").assertDoesNotExist()
        compose.runOnIdle { assertEquals(emptyList<Pair<String, String?>>(), calls) }

        compose.onNodeWithText("Passar a palavra").performClick()
        compose.onNodeWithText("Ana Lima").performClick()
        compose.onNodeWithText("Confirmar destino").performClick()
        compose.onNodeWithText("Finalizar reunião").performClick()
        compose.onNodeWithText("Finalizar a reunião?").assertIsDisplayed()
        compose.onNodeWithText("Finalizar").performClick()
        compose.runOnIdle { assertEquals(listOf("HANDOFF" to "b", "END" to null), calls) }
    }

    @Test
    fun onlyTheParticipantWithReadyCaptureCanReleaseTheirTurn() {
        val capturing = mutableStateOf(false)
        val calls = mutableListOf<String>()
        compose.setContent {
            Column {
                MeetingControls(snapshot(), "a", false, true, capturing.value) { action, _, _ -> calls += action }
            }
        }
        compose.onNodeWithText("Finalizar reunião").assertDoesNotExist()
        compose.onNodeWithText("Encerrar minha fala").assertDoesNotExist()
        compose.runOnIdle { capturing.value = true }
        compose.onNodeWithText("Encerrar minha fala").performClick()
        compose.onNodeWithText("Encerrar sua fala?").assertIsDisplayed()
        compose.onNodeWithText("Voltar").performClick()
        compose.runOnIdle { assertEquals(emptyList<String>(), calls) }
        compose.onNodeWithText("Encerrar minha fala").performClick()
        compose.onNodeWithText("Encerrar fala").performClick()
        compose.runOnIdle { assertEquals(listOf("RELEASE_TURN"), calls) }
    }

    private fun snapshot() = RoomSnapshot(7, "ACTIVE",
        listOf(RoomMember("a", "Maria Costa", true), RoomMember("b", "Ana Lima", true)),
        RoomTurn(TurnToken("turn-a", 4), "a", "CURRENT"))
}
