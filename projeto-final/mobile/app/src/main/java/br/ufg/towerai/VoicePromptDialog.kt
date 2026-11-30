package br.ufg.towerai

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
internal fun VoicePromptDialog(prompt: VoicePrompt, reply: (String?, Boolean) -> Unit) {
    var chosen by remember(prompt.id) { mutableStateOf<String?>(null) }
    val ambiguous = prompt.reason == "AMBIGUOUS"
    val ending = prompt.reason == "END"
    AlertDialog(
        onDismissRequest = { reply(null, false) },
        title = { Text(when {
            ambiguous -> "A quem você quer passar a palavra?"
            ending -> "Finalizar a reunião?"
            else -> "Encerrar sua fala?"
        }) },
        text = {
            if (ambiguous) {
                Column(Modifier.heightIn(max = 280.dp).verticalScroll(rememberScrollState())) {
                    for (candidate in prompt.candidates) {
                        val label = if (prompt.candidates.count { it.name == candidate.name } > 1) {
                            "${candidate.name} · ${candidate.device.takeLast(6)}"
                        } else candidate.name
                        Row(Modifier.fillMaxWidth().clickable(enabled = candidate.available) { chosen = candidate.device },
                            verticalAlignment = Alignment.CenterVertically) {
                            RadioButton(chosen == candidate.device, onClick = null, enabled = candidate.available)
                            Text(if (candidate.available) label else "$label · indisponível")
                        }
                    }
                }
            } else {
                Text(if (ending) "A reunião seguirá para finalização." else "A palavra volta à coordenação quando disponível.")
            }
        },
        confirmButton = {
            TextButton(onClick = { reply(chosen, true) }, enabled = !ambiguous || chosen != null) {
                Text(if (ambiguous) "Confirmar destino" else if (ending) "Finalizar" else "Encerrar fala")
            }
        },
        dismissButton = { TextButton(onClick = { reply(null, false) }) { Text("Voltar") } },
    )
}
