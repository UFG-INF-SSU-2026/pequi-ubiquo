package br.ufg.towerai

import java.time.Instant
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class MultichannelCaptureTest {
    @Test fun usesCaptureSamplesAndSealsAShortTail() {
        var now = 10_000_000_000L
        val capture = MultichannelCapture({ now }, { 200L })
        val server = Instant.parse("2026-12-01T12:00:00Z")
        capture.sent("heartbeat")
        now += 20_000_000
        assertNull(capture.sync("other", server, server))
        assertEquals(5_200L, capture.sync("heartbeat", server, server))
        val stream = capture.open(4, 96_000)
        val begin = 10_010_000_000L
        stream.append(ShortArray(96_500) { 513 }, 96_500, begin)
        capture.seal()
        val first = checkNotNull(capture.next())
        assertEquals(192_000, first.pcm.size)
        assertEquals(1.toByte(), first.pcm[0])
        assertEquals(2.toByte(), first.pcm[1])
        assertEquals(server, first.start)
        assertEquals(server.plusSeconds(6), first.end)
        assertFalse(first.final)
        assertEquals(0L, first.sequence)
        capture.delivered(first)
        val tail = checkNotNull(capture.next())
        assertTrue(tail.final)
        assertEquals(1_000, tail.pcm.size)
        assertEquals(first.end, tail.start)
        assertEquals(first.stream, tail.stream)
        assertEquals(1L, tail.sequence)
        capture.delivered(tail)
        assertNull(capture.next())
    }
}
