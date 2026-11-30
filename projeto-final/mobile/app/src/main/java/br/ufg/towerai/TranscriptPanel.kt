package br.ufg.towerai

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Composable
internal fun TranscriptPanel(lines: List<TranscriptLine>) {
    if (lines.isEmpty()) return
    Text("Transcrição", style = MaterialTheme.typography.titleMedium)
    Column(Modifier.fillMaxWidth()) {
        lines.filter { !it.final }.forEach { line ->
            Text(line.speaker, style = MaterialTheme.typography.labelMedium)
            Text(line.text, style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.testTag("transcript-partial-${line.turnId}"))
        }
        LazyColumn(Modifier.fillMaxWidth().heightIn(max = 240.dp)) {
            items(lines.filter { it.final }.asReversed(), key = { "${it.turnId}:${it.segmentId}" }) { line ->
                Text(line.speaker, style = MaterialTheme.typography.labelMedium)
                Text(line.text, style = MaterialTheme.typography.bodyMedium)
            }
        }
    }
}
