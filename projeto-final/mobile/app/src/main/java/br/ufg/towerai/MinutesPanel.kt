package br.ufg.towerai

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
internal fun MinutesPanel(status: MinutesStatus, coordinator: Boolean, multichannel: Boolean = false,
                          send: (String) -> Unit) {
    var approval by remember(status.version) { mutableStateOf(false) }
    when (status.stage) {
        "DRAINING" -> Text(when {
            multichannel -> "Recebendo os últimos blocos dos microfones."
            status.reason == "DRAIN_WAIT" -> "Ainda aguardando a parada dos microfones e os textos finais."
            else -> "Consolidando os turnos."
        })
        "BUILDING" -> Text("Gerando a ata no computador de processamento.")
        "READY" -> Text(if (status.complete == true) "Ata pronta no computador de processamento."
            else "Ata parcial pronta no computador de processamento.")
        "FAILED" -> if (coordinator) {
            Text(when (status.reason) {
                "EVIDENCE_REJECTED" -> "A ata gerada divergiu das evidências da transcrição."
                "MODEL_ERROR" -> "O modelo local não retornou uma ata válida."
                "ACOUSTIC_ERROR" -> "O processamento local dos áudios falhou."
                else -> "O PDF não pôde ser gerado."
            }, color = MaterialTheme.colorScheme.error)
            TextButton(onClick = { send("RETRY_MINUTES") }) { Text("Tentar gerar novamente") }
        }
        "LOSS" -> if (coordinator) {
            Text("Há lacunas irrecuperáveis na captura.", color = MaterialTheme.colorScheme.error)
            TextButton(onClick = { approval = true }) { Text("Revisar lacunas e gerar ata parcial") }
        }
    }
    if (approval && coordinator && status.stage == "LOSS") {
        AlertDialog(
            onDismissRequest = { approval = false },
            title = { Text("Autorizar uma ata parcial?") },
            text = {
                Column(Modifier.heightIn(max = 250.dp).verticalScroll(rememberScrollState())) {
                    Text("O PDF indicará que o registro está incompleto.")
                    status.losses.forEach { Text(it) }
                }
            },
            confirmButton = {
                TextButton(onClick = { approval = false; send("AUTHORIZE_PARTIAL_MINUTES") }) {
                    Text("Autorizar ata parcial")
                }
            },
            dismissButton = { TextButton(onClick = { approval = false }) { Text("Voltar") } },
        )
    }
}
