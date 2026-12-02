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

class MinutesPanelTest {
    @get:Rule val compose = createComposeRule()

    @Test
    fun coordinatorMustReviewTheGapAndConfirmPartialMinutes() {
        val actions = mutableListOf<String>()
        val admin = mutableStateOf(false)
        val status = MinutesStatus("LOSS", "CAPTURE_LOSS", 4, null, listOf("Turno 1 · frames 1 a 1 ausentes"))
        compose.setContent { Column { MinutesPanel(status, admin.value, send = actions::add) } }
        compose.onNodeWithText("Revisar lacunas e gerar ata parcial").assertDoesNotExist()
        compose.runOnIdle { admin.value = true }
        compose.onNodeWithText("Revisar lacunas e gerar ata parcial").performClick()
        compose.onNodeWithText("Turno 1 · frames 1 a 1 ausentes").assertIsDisplayed()
        compose.onNodeWithText("Voltar").performClick()
        compose.runOnIdle { assertEquals(emptyList<String>(), actions) }
        compose.onNodeWithText("Revisar lacunas e gerar ata parcial").performClick()
        compose.onNodeWithText("Autorizar ata parcial").performClick()
        compose.runOnIdle { assertEquals(listOf("AUTHORIZE_PARTIAL_MINUTES"), actions) }
    }
}
