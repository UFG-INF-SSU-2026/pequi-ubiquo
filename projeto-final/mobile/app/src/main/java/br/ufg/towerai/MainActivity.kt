package br.ufg.towerai

import android.Manifest
import android.content.pm.PackageManager
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val store = ProfileStore(applicationContext)
        setContent {
            val colors = if (isSystemInDarkTheme()) {
                darkColorScheme(primary = Color(0xFF95D5BF))
            } else {
                lightColorScheme(primary = Color(0xFF205C4E))
            }
            MaterialTheme(colorScheme = colors) {
                Surface(Modifier.fillMaxSize()) {
                    Box(Modifier.safeDrawingPadding().imePadding(), contentAlignment = Alignment.TopCenter) {
                        Column(
                            Modifier.widthIn(max = 480.dp).fillMaxWidth()
                                .verticalScroll(rememberScrollState()).padding(24.dp),
                            verticalArrangement = Arrangement.spacedBy(16.dp),
                        ) {
                            Text("Tower AI", style = MaterialTheme.typography.headlineMedium)
                            ProfileFlow(store)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ProfileFlow(store: ProfileStore) {
    var profile by remember { mutableStateOf(store.load()) }
    var editing by rememberSaveable { mutableStateOf(false) }
    var saving by remember { mutableStateOf(false) }
    var saveFailed by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val activeProfile = profile
    if (activeProfile == null || editing) {
        ProfileForm(activeProfile, saving, saveFailed, onSave = { candidate ->
            saving = true
            scope.launch {
                val saved = withContext(Dispatchers.IO) { store.save(candidate) }
                saving = false
                saveFailed = !saved
                if (saved) {
                    profile = candidate
                    editing = false
                }
            }
        }, onCancel = { editing = false })
    } else {
        ReadyScreen(activeProfile) { editing = true }
    }
}

@Composable
private fun ProfileForm(
    current: Profile?,
    saving: Boolean,
    saveFailed: Boolean,
    onSave: (Profile) -> Unit,
    onCancel: () -> Unit,
) {
    var givenName by rememberSaveable { mutableStateOf(current?.givenName.orEmpty()) }
    var familyName by rememberSaveable { mutableStateOf(current?.familyName.orEmpty()) }
    val candidate = Profile.fromInput(givenName, familyName)

    Text("Seu perfil", style = MaterialTheme.typography.titleLarge)
    Text("O nome completo aparece para o grupo e na ata.")
    val options = KeyboardOptions(capitalization = KeyboardCapitalization.Words)
    OutlinedTextField(
        value = givenName, onValueChange = { givenName = it }, label = { Text("Nome") },
        supportingText = { Text("Inclua o nome composto, se houver.") },
        keyboardOptions = options, singleLine = true, modifier = Modifier.fillMaxWidth().testTag("givenName"),
    )
    OutlinedTextField(
        value = familyName, onValueChange = { familyName = it }, label = { Text("Sobrenome") },
        supportingText = { Text("Inclua os sobrenomes que quer usar.") },
        keyboardOptions = options, singleLine = true, modifier = Modifier.fillMaxWidth().testTag("familyName"),
    )
    if (saveFailed) {
        Text("Não foi possível salvar o perfil. Tente novamente.", color = MaterialTheme.colorScheme.error)
    }
    Button(
        onClick = { candidate?.let(onSave) }, enabled = candidate != null && !saving,
        modifier = Modifier.fillMaxWidth().testTag("saveProfile"),
    ) {
        Text("Salvar perfil")
    }
    if (current != null) {
        TextButton(onClick = onCancel, enabled = !saving) { Text("Cancelar") }
    }
}

@Composable
private fun ReadyScreen(profile: Profile, onEdit: () -> Unit) {
    val context = LocalContext.current
    var keyStatus by remember { mutableStateOf<Boolean?>(null) }
    var keyAttempt by remember { mutableStateOf(0) }
    var acknowledged by rememberSaveable { mutableStateOf(false) }
    var permission by remember {
        mutableStateOf(ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) ==
            PackageManager.PERMISSION_GRANTED)
    }
    var permissionDenied by rememberSaveable { mutableStateOf(false) }
    val requestPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
        permission = it
        permissionDenied = !it
    }
    LaunchedEffect(keyAttempt) {
        keyStatus = withContext(Dispatchers.IO) { runCatching { DeviceIdentity.loadOrCreate() }.isSuccess }
    }

    Text(profile.fullName, style = MaterialTheme.typography.titleLarge)
    TextButton(onClick = onEdit) { Text("Editar perfil") }
    when (keyStatus) {
        null -> Text("Preparando a identidade deste aparelho…")
        true -> Text("Identidade do aparelho pronta.")
        false -> {
            Text("Não foi possível preparar a identidade.", color = MaterialTheme.colorScheme.error)
            TextButton(onClick = {
                keyStatus = null
                keyAttempt++
            }) { Text("Tentar novamente") }
        }
    }
    Text("Ciência de captação", style = MaterialTheme.typography.titleLarge)
    Text("Durante a reunião, o microfone do titular envia áudio para transcrição e ata. " +
        "Os outros aparelhos analisam o nível de som localmente.")
    Row(verticalAlignment = Alignment.CenterVertically) {
        Checkbox(
            checked = acknowledged, onCheckedChange = { acknowledged = it },
            modifier = Modifier.testTag("captureNotice"),
        )
        Text("Estou ciente da captação.")
    }
    if (permission) {
        Text("Permissão de microfone concedida.")
    } else {
        Button(
            onClick = { requestPermission.launch(Manifest.permission.RECORD_AUDIO) },
            enabled = acknowledged && keyStatus == true,
        ) { Text("Preparar microfone") }
        if (permissionDenied) Text("Você pode liberar o microfone nas configurações do Android.")
    }
    if (keyStatus == true) IngressScreen(profile, acknowledged)
}
