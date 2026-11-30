package br.ufg.towerai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TranscriptFeedTest {
    @Test
    fun revisionsReplaceAndFinalsSurviveOldDeliveriesAndHistoryReplay() {
        val feed = TranscriptFeed()
        val first = TranscriptLine("turn", 3, "seg-0", 1, "Ana Costa", "Vamos prever", 0, 2000, false)
        val revised = first.copy(revision = 2, text = "Vamos revisar")
        val final = revised.copy(revision = 3, final = true)
        feed.accept(first)
        feed.accept(revised)
        feed.accept(first)
        assertEquals(listOf("Vamos revisar"), feed.state.value.map { it.text })

        val newTail = first.copy(segmentId = "seg-18000", revision = 4, text = " o manual", startMs = 3000)
        feed.accept(newTail)
        feed.accept(final)
        feed.accept(revised)
        feed.accept(final)
        assertEquals(listOf(final, newTail), feed.state.value)
        feed.drain("turn")
        feed.accept(newTail)
        assertEquals(listOf(final), feed.state.value)
        assertTrue(feed.state.value.single().final)
    }
}
