package br.ufg.towerai

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.rabbitmq.client.Connection
import com.rabbitmq.client.ShutdownListener
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.security.cert.X509Certificate
import java.util.UUID

@Composable
internal fun IngressScreen(profile: Profile, acknowledged: Boolean) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var origin by rememberSaveable { mutableStateOf("") }
    var actingAsCoordinator by rememberSaveable { mutableStateOf(false) }
    var root by remember { mutableStateOf<X509Certificate?>(null) }
    var pairingCode by remember { mutableStateOf("") }
    var paired by remember { mutableStateOf<Array<X509Certificate>?>(null) }
    var roomId by rememberSaveable { mutableStateOf("") }
    var joinKey by remember { mutableStateOf("") }
    var joined by remember { mutableStateOf<JoinedRoom?>(null) }
    var connection by remember { mutableStateOf<Connection?>(null) }
    var pending by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf<String?>(null) }
    val requestId = rememberSaveable { UUID.randomUUID().toString() }

    fun perform(action: suspend () -> Unit) {
        pending = true
        message = null
        scope.launch {
            try {
                action()
            } catch (error: CancellationException) {
                throw error
            } catch (error: Exception) {
                message = readableError(error)
            } finally {
                pending = false
            }
        }
    }
    val openCa = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) perform {
            root = withContext(Dispatchers.IO) {
                val input = checkNotNull(context.contentResolver.openInputStream(uri))
                val bytes = input.use {
                    val buffer = ByteArray(16_385)
                    var size = 0
                    while (size < buffer.size) {
                        val count = it.read(buffer, size, buffer.size - size)
                        if (count < 0) break
                        size += count
                    }
                    require(size in 1..16_384)
                    buffer.copyOf(size)
                }
                IngressClient.certificate(bytes).apply {
                    require(basicConstraints >= 0)
                    checkValidity()
                }
            }
            paired = null
        }
    }
    DisposableEffect(connection) {
        val current = connection
        val onShutdown = ShutdownListener {
            scope.launch {
                if (connection === current) connection = null
            }
        }
        current?.addShutdownListener(onShutdown)
        onDispose {
            current?.removeShutdownListener(onShutdown)
            current?.abort()
        }
    }

    Text("Acesso à sala", style = MaterialTheme.typography.titleLarge)
    val currentRoom = joined
    if (currentRoom != null) {
        val audio = remember(currentRoom) { AudioSpool() }
        Text(if (currentRoom.role == "COORDINATOR") "Coordenador" else "Participante")
        Text("Sala ${currentRoom.roomId}")
        currentRoom.joinKey?.let { Text("Chave de ingresso $it") }
        if (connection?.isOpen == true) Text("Conectado ao RabbitMQ.")
        Button(
            enabled = !pending && connection?.isOpen != true,
            onClick = { perform {
                val ca = checkNotNull(root)
                val client = IngressClient(origin, ca)
                connection = withContext(Dispatchers.IO) { client.connect(currentRoom) }
            } },
        ) { Text("Conectar ao RabbitMQ") }
        connection?.takeIf { it.isOpen }?.let { MeetingPanel(currentRoom, it, audio) }
        message?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        return
    }

    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        TextButton(onClick = { actingAsCoordinator = false }, enabled = !pending && actingAsCoordinator) {
            Text("Participante")
        }
        TextButton(onClick = { actingAsCoordinator = true }, enabled = !pending && !actingAsCoordinator) {
            Text("Coordenação")
        }
    }
    Text(if (actingAsCoordinator) "Pareamento presencial" else "Entrar como participante")
    OutlinedTextField(
        value = origin, onValueChange = { origin = it; paired = null },
        enabled = !pending, singleLine = true,
        label = { Text("Endereço HTTPS do processamento") }, modifier = Modifier.fillMaxWidth(),
    )
    TextButton(onClick = { openCa.launch(arrayOf("*/*")) }, enabled = !pending) {
        Text(if (root == null) "Importar certificado da CA local" else "Trocar certificado da CA local")
    }
    val available = root != null && origin.isNotBlank() && !pending
    if (actingAsCoordinator) {
        if (paired == null) {
            OutlinedTextField(
                value = pairingCode, onValueChange = { pairingCode = it.take(6) },
                enabled = !pending, singleLine = true, label = { Text("Código de pareamento") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
                visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth(),
            )
            Button(
                enabled = available && pairingCode.length == 6 && acknowledged,
                onClick = { perform {
                    val client = IngressClient(origin, checkNotNull(root))
                    val code = pairingCode
                    paired = withContext(Dispatchers.IO) { client.pair(profile, code) }
                    pairingCode = ""
                } },
            ) { Text("Parear") }
        } else {
            Button(
                enabled = available && acknowledged,
                onClick = { perform {
                    val client = IngressClient(origin, checkNotNull(root))
                    val certificate = checkNotNull(paired)
                    joined = withContext(Dispatchers.IO) { client.create(profile, requestId, certificate) }
                } },
            ) { Text("Criar sala") }
            TextButton(onClick = { paired = null }, enabled = !pending) { Text("Usar novo código") }
        }
    } else {
        OutlinedTextField(
            value = roomId, onValueChange = { roomId = it.take(32) },
            enabled = !pending, singleLine = true,
            label = { Text("ID da sala") }, modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = joinKey, onValueChange = { joinKey = it.take(32) },
            enabled = !pending, singleLine = true, label = { Text("Chave de ingresso") },
            visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth(),
        )
        Button(
            enabled = available && acknowledged && roomId.length == 32 && joinKey.length == 32,
            onClick = { perform {
                val client = IngressClient(origin, checkNotNull(root))
                val room = roomId.trim()
                val key = joinKey.trim()
                joined = withContext(Dispatchers.IO) { client.join(profile, room, key, requestId) }
                joinKey = ""
            } },
        ) { Text("Entrar na sala") }
    }
    if (pending) Text("Aguardando resposta…")
    message?.let { Text(it, color = MaterialTheme.colorScheme.error) }
}

private fun readableError(error: Exception): String = when ((error as? IngressError)?.code) {
    "PAIRING_UNAVAILABLE", "PAIRING_LOCKED" -> "Código indisponível. Solicite um novo no computador."
    "JOIN_UNAVAILABLE" -> "Confirme o ID, a chave e se a sala está aceitando participantes."
    "REQUEST_CONFLICT" -> "Os dados divergem da tentativa anterior. Confira o perfil e o acesso."
    "BROKER_UNAVAILABLE" -> "O broker está indisponível. Tente novamente com os mesmos dados."
    else -> "Falha ao conectar. Confira o endereço, o certificado e a conexão local."
}
