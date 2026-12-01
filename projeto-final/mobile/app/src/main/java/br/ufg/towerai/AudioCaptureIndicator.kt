package br.ufg.towerai

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.flow.StateFlow

private val barWeights = floatArrayOf(.32f, .64f, .84f, 1f, .84f, .64f, .32f)

@Composable
internal fun AudioCaptureIndicator(recording: Boolean, primary: Boolean, signal: StateFlow<Float>) {
    val measured by signal.collectAsState()
    val level by animateFloatAsState(if (recording) measured else 0f, tween(160), label = "nível de áudio")
    val color = if (recording) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline
    Column(
        modifier = Modifier.fillMaxWidth(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Canvas(Modifier.widthIn(max = 176.dp).fillMaxWidth().height(62.dp)) {
            val step = size.width / barWeights.size
            val width = step * .34f
            barWeights.forEachIndexed { index, weight ->
                val height = size.height * (.12f + .84f * weight * level)
                drawRoundRect(
                    color = color,
                    topLeft = Offset(step * (index + .5f) - width / 2, (size.height - height) / 2),
                    size = Size(width, height),
                    cornerRadius = CornerRadius(width / 2),
                )
            }
        }
        Text(
            when {
                !recording -> "Captação em espera"
                measured > 0f -> "Recebendo áudio"
                else -> "Aguardando áudio"
            },
            style = MaterialTheme.typography.bodyMedium,
            textAlign = TextAlign.Center,
        )
        if (primary) {
            Text("Microfone principal da sala", style = MaterialTheme.typography.titleMedium, textAlign = TextAlign.Center)
            Text("Selecionado pela qualidade da captação.", style = MaterialTheme.typography.bodyMedium,
                textAlign = TextAlign.Center)
        }
    }
}
