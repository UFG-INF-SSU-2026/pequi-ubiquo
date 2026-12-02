package br.ufg.towerai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.PI
import kotlin.math.sin
import kotlin.random.Random

class PassiveMeterTest {
    @Test
    fun detectsQuietVoiceAboveTheNoiseFloor() {
        val readings = mutableListOf<AmbientReading>()
        val meter = PassiveMeter(readings::add)
        val random = Random(32)
        val roomNoise = ShortArray(16_000) { random.nextInt(-25, 26).toShort() }
        meter.append(roomNoise, roomNoise.size)
        val voice = ShortArray(16_000) { (185 * sin(2 * PI * 220 * it / 16_000)).toInt().toShort() }
        meter.append(voice, voice.size)
        assertFalse(readings.first().speech)
        assertTrue(readings.last().dbfs in -50.0..-45.0)
        assertTrue(readings.last().speech)
        assertTrue(readings.last().snrDb >= 6)
    }

    @Test
    fun reportsOnlyAggregatesAtOneSecondAndDetectsVoicedEnergy() {
        val readings = mutableListOf<AmbientReading>()
        val meter = PassiveMeter(readings::add)
        meter.append(ShortArray(15_999), 15_999)
        assertTrue(readings.isEmpty())
        meter.append(shortArrayOf(0), 1)
        assertEquals(AmbientReading(-120.0, false), readings.single())
        meter.append(ShortArray(16_000) { 1800 }, 16_000)
        assertFalse(readings.last().speech)
        val random = Random(17)
        val noise = ShortArray(16_000) { random.nextInt(-3000, 3001).toShort() }
        meter.append(noise, noise.size)
        assertFalse(readings.last().speech)
        val voice = ShortArray(16_000) { (1800 * sin(2 * PI * 220 * it / 16_000)).toInt().toShort() }
        meter.append(voice, voice.size)
        assertTrue(readings.last().speech)
        assertTrue(readings.last().dbfs in -30.0..-25.0)
    }

    @Test
    fun measuresPassiveSpeechOnLocalPortugueseCorpus() {
        val path = System.getenv("TOWER_PASSIVE_PCM")
        assumeTrue(!path.isNullOrBlank())
        val source = File(checkNotNull(path)).readBytes()
        val pcm = ShortArray(source.size / 2)
        ByteBuffer.wrap(source).order(ByteOrder.LITTLE_ENDIAN).asShortBuffer().get(pcm)
        val readings = mutableListOf<AmbientReading>()
        val meter = PassiveMeter(readings::add)
        meter.append(pcm, pcm.size)
        val windows = readings.size
        val voiced = readings.count { it.speech }
        assertTrue(windows > 0 && voiced > 0)
        val report = System.getenv("TOWER_SENSING_REPORT")
        val result = "Janelas pt-BR de 1 s: $windows; VAD positivo: $voiced; RMS: ${readings.map { it.dbfs }}"
        if (report != null) File(report).writeText(result)
        println(result)
    }
}
