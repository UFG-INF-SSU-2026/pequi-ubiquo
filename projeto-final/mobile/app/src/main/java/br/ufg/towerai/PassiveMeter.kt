package br.ufg.towerai

import kotlin.math.log10

internal data class AmbientReading(val dbfs: Double, val speech: Boolean)

internal class PassiveMeter(private val onReading: (AmbientReading) -> Unit) {
    private var level = 0L
    private var blockLevel = 0L
    private var count = 0
    private var crossingCount = 0
    private var previous = 0
    private var voicedBlocks = 0

    fun append(samples: ShortArray, length: Int) {
        for (index in 0 until length) {
            val value = samples[index].toInt()
            val energy = value.toLong() * value
            level += energy
            blockLevel += energy
            if ((previous < 0) != (value < 0)) crossingCount++
            previous = value
            count++
            if (count % 320 == 0) {
                if (crossingCount in 2..84 && dbfs(blockLevel, 320) >= -42) voicedBlocks++
                crossingCount = 0
                blockLevel = 0
            }
            if (count == 16_000) {
                onReading(AmbientReading(dbfs(level, count), voicedBlocks >= 6))
                count = 0
                level = 0
                voicedBlocks = 0
            }
        }
    }

    private fun dbfs(energy: Long, size: Int): Double =
        if (energy == 0L) -120.0 else (10 * log10(energy / (size * 32768.0 * 32768.0))).coerceAtLeast(-120.0)
}
