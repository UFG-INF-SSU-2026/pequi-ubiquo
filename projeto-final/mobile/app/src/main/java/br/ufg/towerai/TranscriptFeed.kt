package br.ufg.towerai

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

internal data class TranscriptLine(
    val turnId: String,
    val tokenVersion: Long,
    val segmentId: String,
    val revision: Long,
    val speaker: String,
    val text: String,
    val startMs: Long,
    val sourceEndMs: Long,
    val final: Boolean,
)

internal class TranscriptFeed {
    private val finals = mutableMapOf<Pair<String, String>, TranscriptLine>()
    private val partials = mutableMapOf<String, TranscriptLine>()
    private val drained = MutableStateFlow<Set<String>>(emptySet())
    val drainedTurns = drained.asStateFlow()
    private val visible = MutableStateFlow<List<TranscriptLine>>(emptyList())
    val state = visible.asStateFlow()

    fun accept(line: TranscriptLine) {
        val key = line.turnId to line.segmentId
        if (line.final) {
            finals.putIfAbsent(key, line)
            if (partials[line.turnId]?.segmentId == line.segmentId) partials.remove(line.turnId)
        } else {
            val observed = partials[line.turnId]?.revision ?: -1
            if (line.turnId in drained.value || key in finals || line.revision <= observed) return
            partials[line.turnId] = line
        }
        refresh()
    }

    fun drain(turnId: String) {
        drained.value = drained.value + turnId
        partials.remove(turnId)
        refresh()
    }

    private fun refresh() {
        visible.value = (finals.values + partials.values).filter { it.text.isNotBlank() }
            .sortedWith(compareBy(TranscriptLine::tokenVersion, TranscriptLine::startMs, TranscriptLine::revision))
    }
}
