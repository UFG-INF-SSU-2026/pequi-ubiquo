package br.ufg.towerai

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class AudioSpoolTest {
    private val turn = TurnToken("turn", 1)

    @Test
    fun usesLittleEndianAndSealsTheTailAtTheSampleOffset() {
        val spool = AudioSpool()
        spool.open(turn, "first")
        spool.append(turn, shortArrayOf(1, 2), 2)
        assertNull(spool.next("first", turn))
        spool.activate(turn)
        spool.append(turn, ShortArray(7999) { 0x1234 }, 7999)
        spool.append(turn, shortArrayOf(-2, 1, -256), 3)
        val regular = checkNotNull(spool.next("first", turn))
        assertEquals(0L, regular.sequence)
        assertEquals(16000, regular.pcm.size)
        assertArrayEquals(byteArrayOf(0x34, 0x12, -2, -1), regular.pcm.copyOfRange(15996, 16000))
        spool.attempt(regular, "first")
        spool.seal(turn)
        assertEquals(AudioProgress(0, 1, -1, true), spool.progress(turn))
        assertNull(spool.next("first", turn))
        spool.reconcile(turn, 0, listOf(1L..1L))
        val tail = checkNotNull(spool.next("second", null))
        assertEquals("first", tail.captureSession)
        assertEquals(8000L, tail.offset)
        assertEquals(1, tail.durationMs)
        assertArrayEquals(byteArrayOf(1, 0, 0, -1), tail.pcm)
        spool.admitted(turn, tail.sequence, 1)
        assertEquals(AudioProgress(0, 1, 1, true), spool.progress(turn))
        assertNull(spool.next("second", null))
    }

    @Test
    fun keepsOnlyBoundedPendingFramesAndRetriesOnlyDeclaredGaps() {
        val spool = AudioSpool(capacity = 2)
        spool.open(turn, "first")
        spool.activate(turn)
        spool.append(turn, ShortArray(24000), 24000)
        val second = checkNotNull(spool.next("first", turn))
        assertEquals(1L, second.sequence)
        spool.attempt(second, "first")
        assertEquals(2L, spool.next("first", turn)?.sequence)
        spool.seal(turn)
        assertNull(spool.next("second", null))
        spool.reconcile(turn, -1, listOf(0L..1L))
        assertEquals(second, spool.next("second", null))
        spool.attempt(second, "second")
        assertNull(spool.next("second", null))
        assertEquals(second, spool.next("third", null))
    }
}
