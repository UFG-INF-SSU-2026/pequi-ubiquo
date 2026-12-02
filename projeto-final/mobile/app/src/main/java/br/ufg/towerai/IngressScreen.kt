package br.ufg.towerai

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.util.Base64
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import com.rabbitmq.client.Connection
import com.rabbitmq.client.ShutdownListener
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.security.cert.X509Certificate
import java.util.UUID

@Composable
internal fun IngressScreen(creating: Boolean?, selectMode: (Boolean?) -> Unit) {
    val context = LocalContext.current
    val saved = remember { context.getSharedPreferences("room_access", Context.MODE_PRIVATE) }
    val scope = rememberCoroutineScope()
    var acknowledged by remember { mutableStateOf(saved.getBoolean("capture_notice", false)) }
    var origin by rememberSaveable { mutableStateOf(saved.getString("origin", "").orEmpty()) }
    var root by remember {
        mutableStateOf(saved.getString("ca", null)?.let {
            runCatching {
                IngressClient.certificate(Base64.decode(it, Base64.DEFAULT)).apply { checkValidity() }
            }.getOrNull()
        })
    }
    var paired by remember { mutableStateOf<Array<X509Certificate>?>(null) }
    var code by rememberSaveable { mutableStateOf("") }
    var duration by rememberSaveable { mutableStateOf("") }
    var requestId by rememberSaveable { mutableStateOf(UUID.randomUUID().toString()) }
    var joined by remember { mutableStateOf<JoinedRoom?>(null) }
    var connection by remember { mutableStateOf<Connection?>(null) }
    var pending by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf<String?>(null) }
    var microphone by remember {
        mutableStateOf(ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) ==
            PackageManager.PERMISSION_GRANTED)
    }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
        microphone = it
    }
    LaunchedEffect(creating, acknowledged) {
        if (creating != null && acknowledged && !microphone) {
            permission.launch(Manifest.permission.RECORD_AUDIO)
        }
    }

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
            val certificate = withContext(Dispatchers.IO) {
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
            root = certificate
            saved.edit().putString("ca", Base64.encodeToString(certificate.encoded, Base64.NO_WRAP)).apply()
            paired = null
        }
    }

    DisposableEffect(connection) {
        val current = connection
        val onShutdown = ShutdownListener {
            scope.launch {
                if (current === connection) {
                    connection = null
                    message = "Conexão interrompida. Tente reconectar."
                }
            }
        }
        current?.addShutdownListener(onShutdown)
        onDispose {
            current?.removeShutdownListener(onShutdown)
            current?.abort()
        }
    }

    fun returnToStart() {
        connection = null
        joined = null
        paired = null
        selectMode(null)
        code = ""
        duration = ""
        message = null
        requestId = UUID.randomUUID().toString()
    }

    val mode = creating
    if (mode == null) {
        val button = Modifier.widthIn(max = 280.dp).fillMaxWidth()
        Button(onClick = { selectMode(true) }, modifier = button) { Text("Criar") }
        OutlinedButton(onClick = { selectMode(false) }, modifier = button) { Text("Conectar") }
        return
    }

    if (!acknowledged) {
        Text("Ciência de captação", style = MaterialTheme.typography.titleLarge)
        Text("Os celulares analisam o som da sala. O microfone selecionado envia áudio para transcrição e geração da ata. " +
            "O áudio e as medições podem ficar armazenados por até 1 dia, a transcrição separada por até 7 dias " +
            "e os PDFs da ata por até 90 dias.")
        Button(onClick = { perform {
            acknowledged = withContext(Dispatchers.IO) { saved.edit().putBoolean("capture_notice", true).commit() }
            if (!acknowledged) message = "Não foi possível salvar a ciência. Tente novamente."
        } }, enabled = !pending) { Text("Estou ciente") }
        message?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        TextButton(onClick = ::returnToStart, enabled = !pending) { Text("Voltar") }
        return
    }

    val room = joined
    if (room != null) {
        val audio = remember(room) { AudioSpool() }
        val multichannel = remember(room) { MultichannelCapture() }
        room.joinKey?.let { key ->
            Text("Código da sala")
            SelectionContainer { Text(key, style = MaterialTheme.typography.headlineSmall) }
        }
        val current = connection
        if (current?.isOpen == true) {
            Text("Conectado à reunião")
            MeetingPanel(room, current, audio, multichannel)
        } else if (!pending) {
            Button(onClick = { perform {
                val client = IngressClient(origin, checkNotNull(root))
                connection = withContext(Dispatchers.IO) { client.connect(room) }
            } }) { Text("Reconectar") }
        }
        if (pending) Text("Conectando à reunião…")
        message?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        TextButton(onClick = ::returnToStart, enabled = !pending) { Text("Sair da sala") }
        return
    }

    Text(if (mode) "Criar sala" else "Conectar à sala", style = MaterialTheme.typography.titleLarge)
    if (microphone) {
        Text("Microfone autorizado")
    } else {
        TextButton(onClick = { permission.launch(Manifest.permission.RECORD_AUDIO) }) {
            Text("Permitir microfone")
        }
    }
    OutlinedTextField(
        value = origin, onValueChange = { origin = it; paired = null },
        enabled = !pending, singleLine = true, label = { Text("Endereço do processamento") },
        modifier = Modifier.fillMaxWidth(),
    )
    TextButton(onClick = { openCa.launch(arrayOf("*/*")) }, enabled = !pending) {
        Text(if (root == null) "Importar certificado local" else "Trocar certificado local")
    }
    if (!mode || paired == null) {
        OutlinedTextField(
            value = code, onValueChange = { code = it.filter { digit -> digit in '0'..'9' }.take(6) },
            enabled = !pending, singleLine = true,
            label = { Text(if (mode) "Código de pareamento" else "Código da sala") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            modifier = Modifier.fillMaxWidth(),
        )
    }
    val minutes = duration.toIntOrNull()
    if (mode) {
        OutlinedTextField(
            value = duration, onValueChange = { duration = it.filter { digit -> digit in '0'..'9' }.take(5) },
            enabled = !pending, singleLine = true, label = { Text("Duração em minutos (opcional)") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            modifier = Modifier.fillMaxWidth(),
        )
    }
    Button(
        enabled = !pending && root != null && origin.isNotBlank() && (code.length == 6 || mode && paired != null) &&
            (!mode || duration.isEmpty() || minutes != null && minutes > 0),
        onClick = { perform {
            val client = IngressClient(origin.trim(), checkNotNull(root))
            val result = if (mode) {
                val credentials = paired ?: withContext(Dispatchers.IO) { client.pairHost(code) }
                    .also { paired = it }
                withContext(Dispatchers.IO) { client.createSensorRoom(requestId, credentials, minutes?.times(60)) }
            } else {
                withContext(Dispatchers.IO) { client.joinSensorRoom(code, requestId) }
            }
            saved.edit().putString("origin", origin.trim()).apply()
            joined = result
            connection = withContext(Dispatchers.IO) { client.connect(result) }
        } },
        modifier = Modifier.fillMaxWidth(),
    ) { Text(if (mode) "Criar sala" else "Entrar na sala") }
    if (pending) Text("Conectando à reunião…")
    message?.let { Text(it, color = MaterialTheme.colorScheme.error) }
    TextButton(onClick = ::returnToStart, enabled = !pending) { Text("Voltar") }
}

private fun readableError(error: Exception): String = when ((error as? IngressError)?.code) {
    "PAIRING_UNAVAILABLE", "PAIRING_LOCKED" -> "Código de pareamento indisponível. Solicite outro no computador."
    "JOIN_UNAVAILABLE" -> "O código da sala está incorreto ou a reunião já foi encerrada."
    "JOIN_THROTTLED" -> "Muitas tentativas. Aguarde um minuto para tentar de novo."
    "BROKER_UNAVAILABLE", "CODE_UNAVAILABLE", "STORE_UNAVAILABLE" ->
        "A reunião está indisponível. Confira o processamento e tente de novo."
    else -> "Falha ao conectar. Confira o endereço, o certificado e a rede local."
}
