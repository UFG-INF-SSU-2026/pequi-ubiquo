package br.ufg.towerai

import kotlin.math.log10

internal data class AmbientReading(
    val dbfs: Double,
    val speech: Boolean,
    val snrDb: Double = 0.0,
    val clippedFraction: Double = 0.0,
)

internal class PassiveMeter(private val onReading: (AmbientReading) -> Unit) {
    private var level = 0L
    private var blockLevel = 0L
    private var count = 0
    private var crossingCount = 0
    private var previous = 0
    private var voicedBlocks = 0
    private var speechLevel = 0L
    private var noiseDbfs = -65.0
    private var clipped = 0

    fun append(samples: ShortArray, length: Int) {
        for (index in 0 until length) {
            val value = samples[index].toInt()
            val energy = value.toLong() * value
            level += energy
            blockLevel += energy
            if (value <= -32_112 || value >= 32_112) clipped++
            if ((previous < 0) != (value < 0)) crossingCount++
            previous = value
            count++
            if (count % 320 == 0) {
                val blockDbfs = dbfs(blockLevel, 320)
                val standsOutFromNoise = blockDbfs >= -52 && blockDbfs >= noiseDbfs + 6
                if (crossingCount in 2..84 && (blockDbfs >= -42 || standsOutFromNoise)) {
                    voicedBlocks++
                    speechLevel += blockLevel
                } else {
                    noiseDbfs = noiseDbfs * 0.92 + blockDbfs.coerceAtLeast(-90.0) * 0.08
                }
                crossingCount = 0
                blockLevel = 0
            }
            if (count == 16_000) {
                val speech = voicedBlocks >= 6
                val snr = if (speech) (dbfs(speechLevel, voicedBlocks * 320) - noiseDbfs).coerceIn(-120.0, 120.0) else 0.0
                onReading(AmbientReading(dbfs(level, count), speech, snr, clipped.toDouble() / count))
                count = 0
                level = 0
                voicedBlocks = 0
                speechLevel = 0
                clipped = 0
            }
        }
    }

    private fun dbfs(energy: Long, size: Int): Double =
        if (energy == 0L) -120.0 else (10 * log10(energy / (size * 32768.0 * 32768.0))).coerceAtLeast(-120.0)
}
