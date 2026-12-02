package br.ufg.towerai

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import com.rabbitmq.client.Connection
import kotlinx.coroutines.CancellationException

@Composable
internal fun MeetingPanel(room: JoinedRoom, connection: Connection, audio: AudioSpool,
                          multichannel: MultichannelCapture = MultichannelCapture()) {
    val context = LocalContext.current
    val client = remember(connection) { RoomSession(room, connection, audio, multichannel) }
    val snapshot by client.snapshot.collectAsState()
    val feedback by client.feedback.collectAsState()
    val available by MicrophoneService.isAvailable.collectAsState()
    val capturing by MicrophoneService.isCapturing.collectAsState()
    val sensing by MicrophoneService.isSensing.collectAsState()
    val voice by client.voicePrompt.collectAsState()
    val quality by client.quality.collectAsState()
    val minutes by client.minutes.collectAsState()
    var microphoneError by remember { mutableStateOf<String?>(null) }
    fun armMicrophone() {
        if (ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) !=
            PackageManager.PERMISSION_GRANTED) {
            microphoneError = "Conceda a permissão de microfone nas configurações do Android."
            return
        }
        val result = runCatching {
            ContextCompat.startForegroundService(context, Intent(context, MicrophoneService::class.java))
        }
        microphoneError = if (result.isFailure) "Abra o app e habilite o microfone novamente." else null
    }
    DisposableEffect(room, connection) {
        if (room.sensorNetwork && !available) armMicrophone()
        onDispose { if (room.sensorNetwork) MicrophoneService.instance?.disarm() }
    }
    LaunchedEffect(client) {
        try {
            client.run()
        } catch (error: CancellationException) {
            throw error
        } catch (_: Exception) {
            connection.abort()
        }
    }
    if (!available) {
        TextButton(onClick = ::armMicrophone) { Text("Habilitar microfone da sala") }
    } else {
        TextButton(onClick = { MicrophoneService.instance?.disarm() }) { Text("Desabilitar microfone") }
    }
    microphoneError?.let { Text(it, color = MaterialTheme.colorScheme.error) }
    feedback?.let { Text(it, color = MaterialTheme.colorScheme.error) }
    val view = snapshot
    if (view == null) Text("Sincronizando a sala…") else {
        if (!room.sensorNetwork && view.members.groupingBy { it.name }.eachCount().any { it.value > 1 }) {
            Text("Seu aparelho · ${room.deviceId.takeLast(6)}")
        }
        MeetingControls(view, room.deviceId, room.role == "COORDINATOR", available, capturing,
            sensorNetwork = room.sensorNetwork, send = client::command)
        if (view.multichannel && view.state == "ACTIVE") {
            Text(if (capturing) "Microfone captando" else "Microfone sem captação")
        } else if (room.sensorNetwork && view.state in setOf("WAITING", "ACTIVE", "PAUSED")) {
            val current = view.turn?.takeIf { view.state == "ACTIVE" && it.phase == "CURRENT" }
            AudioCaptureIndicator(
                recording = capturing || sensing,
                primary = current?.device == room.deviceId,
                signal = MicrophoneService.signalLevel,
            )
        } else if (sensing && !room.sensorNetwork) {
            Text("Sensoriamento passivo")
        }
        if (!room.sensorNetwork && room.role == "COORDINATOR" && view.state == "ACTIVE") {
            CaptureStatus(quality?.takeIf { it.version == view.version })
        }
        voice?.takeIf { capturing && !room.sensorNetwork }?.let { prompt ->
            VoicePromptDialog(prompt) { target, confirm -> client.replyVoice(prompt, target, confirm) }
        }
        minutes?.takeIf { it.version == view.version }?.let { status ->
            MinutesPanel(status, room.role == "COORDINATOR", multichannel = view.multichannel) { action ->
                client.command(action, view)
            }
        }
    }
}

@Composable
internal fun MeetingControls(
    view: RoomSnapshot,
    device: String,
    coordinator: Boolean,
    available: Boolean,
    capturing: Boolean,
    sensorNetwork: Boolean = false,
    send: (String, RoomSnapshot, String?) -> Unit,
) {
    var modal by remember(view.version, view.turn, capturing) { mutableStateOf<String?>(null) }
    var selected by remember(view.version, view.turn, modal) { mutableStateOf<String?>(null) }
    val myTurn = view.turn?.takeIf { it.device == device && it.phase == "CURRENT" }
    val speaking = myTurn != null && capturing
    val active = view.state == "ACTIVE"
    val callerCanTransfer = !sensorNetwork && active && (coordinator || speaking) &&
        (view.turn == null || view.turn.phase == "CURRENT")
    val speakerId = view.turn?.takeIf { it.phase == "CURRENT" }?.device
    val speaker = view.members.firstOrNull { it.device == speakerId }
    val displayState = when (view.state) {
        "WAITING" -> "Aguardando início"
        "ACTIVE" -> "Reunião ativa"
        "PAUSED" -> "Reunião pausada"
        "RECOVERING" -> "Recuperando a sala"
        "FINALIZING" -> "Finalizando a reunião"
        "FINALIZATION_FAILED" -> "Falha na finalização"
        "CLOSED" -> "Reunião concluída"
        else -> "Sincronizando a sala"
    }
    Text(displayState, style = MaterialTheme.typography.titleLarge)
    if (!sensorNetwork) {
        Text(when {
            speaking -> "Microfone ativo · sua vez de falar"
            view.turn?.phase == "REVOKING" -> "Aguardando confirmação de parada"
            view.turn?.phase == "OFFERED" -> "Aguardando prontidão do microfone"
            speaker != null -> "Com a palavra: ${speaker.name}"
            active -> "Sem orador"
            else -> "Microfone desligado"
        })
    }
    if (coordinator) {
        when (view.state) {
            "WAITING" -> Button(onClick = { send("START", view, null) }, enabled = available) { Text("Iniciar reunião") }
            "ACTIVE" -> TextButton(onClick = { send("PAUSE", view, null) }) { Text("Pausar reunião") }
            "PAUSED" -> Button(onClick = { send("RESUME", view, null) }, enabled = available && view.turn == null) {
                Text("Retomar reunião")
            }
        }
        if (view.state in setOf("WAITING", "ACTIVE", "PAUSED", "RECOVERING")) {
            TextButton(onClick = { modal = "END" }) { Text("Finalizar reunião") }
        }
        if (callerCanTransfer && available && view.turn?.device != device) {
            TextButton(onClick = { send("RECLAIM_TOKEN", view, null) }) { Text("Pegar a palavra") }
        }
    }
    if (callerCanTransfer) {
        Button(onClick = { modal = "HANDOFF" }) { Text("Passar a palavra") }
    }
    if (!sensorNetwork && active && speaking && !coordinator) {
        TextButton(onClick = { modal = "RELEASE_TURN" }) { Text("Encerrar minha fala") }
    }

    if (modal == "HANDOFF") {
        val candidates = view.members.filter { it.device != view.turn?.device }
        AlertDialog(
            onDismissRequest = { modal = null },
            title = { Text("Passar a palavra") },
            text = {
                Column(Modifier.heightIn(max = 280.dp).verticalScroll(rememberScrollState())) {
                    if (candidates.isEmpty()) Text("Nenhum outro aparelho na sala.")
                    for (candidate in candidates) {
                        val sameName = view.members.count { it.name == candidate.name } > 1
                        val label = if (sameName) "${candidate.name} · ${candidate.device.takeLast(6)}" else candidate.name
                        Row(
                            Modifier.fillMaxWidth().clickable(enabled = candidate.available) { selected = candidate.device },
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            RadioButton(selected == candidate.device, onClick = null, enabled = candidate.available)
                            Text(if (candidate.available) label else "$label · indisponível")
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = {
                    selected?.let { send("HANDOFF", view, it) }
                    modal = null
                }, enabled = candidates.any { it.device == selected && it.available }) { Text("Confirmar destino") }
            },
            dismissButton = { TextButton(onClick = { modal = null }) { Text("Ninguém / voltar") } },
        )
    }
    if (modal == "END" || modal == "RELEASE_TURN") {
        val ending = modal == "END"
        AlertDialog(
            onDismissRequest = { modal = null },
            title = { Text(if (ending) "Finalizar a reunião?" else "Encerrar sua fala?") },
            text = { Text(if (ending) "A reunião seguirá para finalização." else "A palavra volta à coordenação quando disponível.") },
            confirmButton = {
                TextButton(onClick = {
                    send(if (ending) "END" else "RELEASE_TURN", view, null)
                    modal = null
                }) { Text(if (ending) "Finalizar" else "Encerrar fala") }
            },
            dismissButton = { TextButton(onClick = { modal = null }) { Text("Voltar") } },
        )
    }
}

@Composable
internal fun CaptureStatus(quality: CaptureQuality?) {
    val label = when (quality?.condition) {
        "POSSIBLE_CAPTURE_FAILURE" -> "Possível falha de captação. Verifique o microfone do orador."
        "AWAITING_SPEAKER" -> "Captação · aguardando orador"
        "NORMAL_SILENCE" -> "Captação · silêncio"
        "AUDIO_PRESENT" -> "Captação · áudio do orador recebido"
        "OFF" -> return
        else -> "Captação · sinais insuficientes ou vencidos"
    }
    Text(label, color = if (quality?.condition == "POSSIBLE_CAPTURE_FAILURE") MaterialTheme.colorScheme.error
        else MaterialTheme.colorScheme.onSurface)
    if (quality != null && quality.count > 0) {
        Text("${quality.count} ${if (quality.count == 1) "sensor recente" else "sensores recentes"}",
            style = MaterialTheme.typography.labelMedium)
    }
}
