package br.ufg.towerai

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            var creating by rememberSaveable { mutableStateOf<Boolean?>(null) }
            val home = creating == null
            val colors = if (isSystemInDarkTheme()) {
                darkColorScheme(primary = Color(0xFF95D5BF))
            } else {
                lightColorScheme(primary = Color(0xFF205C4E))
            }
            MaterialTheme(colorScheme = colors) {
                Surface(Modifier.fillMaxSize()) {
                    Box(
                        Modifier.fillMaxSize().safeDrawingPadding().imePadding(),
                        contentAlignment = if (home) Alignment.Center else Alignment.TopCenter,
                    ) {
                        Column(
                            Modifier.widthIn(max = 480.dp).fillMaxWidth()
                                .verticalScroll(rememberScrollState()).padding(24.dp),
                            verticalArrangement = Arrangement.spacedBy(16.dp),
                            horizontalAlignment = if (home) Alignment.CenterHorizontally else Alignment.Start,
                        ) {
                            Text("Tower AI", style = MaterialTheme.typography.headlineMedium)
                            IngressScreen(creating) { creating = it }
                        }
                    }
                }
            }
        }
    }
}
