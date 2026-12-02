package br.ufg.towerai

import android.os.SystemClock
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.time.Duration
import java.time.Instant
import java.util.UUID
import java.util.concurrent.ArrayBlockingQueue

internal data class ChannelChunk(
    val id: String, val version: Long, val stream: String, val sequence: Long,
    val start: Instant, val end: Instant, val final: Boolean, val pcm: ByteArray,
)

internal class MultichannelCapture(
    private val nanos: () -> Long = System::nanoTime,
    private val elapsed: () -> Long = SystemClock::elapsedRealtime,
) {
    private val pending = ArrayBlockingQueue<ChannelChunk>(32)
    private var nonce = ""
    private var sentAt = 0L
    private var bestAt = 0L
    private var bestRtt = Long.MAX_VALUE
    @Volatile private var clock: Pair<Long, Instant>? = null
    private var stream: Stream? = null

    fun sent(id: String) {
        nonce = id
        sentAt = nanos()
    }

    fun sync(id: String, received: Instant, sent: Instant): Long? {
        val now = nanos()
        if (id != nonce) return null
        val handling = Duration.between(received, sent).toNanos()
        val rtt = now - sentAt - handling
        if (handling < 0 || rtt !in 0..1_000_000_000L) return null
        if (now - bestAt > 15_000_000_000L || rtt < bestRtt) {
            clock = (sentAt + (now - sentAt) / 2) to received.plusNanos(handling / 2)
            bestRtt = rtt
            bestAt = now
        }
        return deadline()
    }

    fun deadline(): Long? = if (clock != null && nanos() - bestAt < 15_000_000_000L)
        elapsed() + 5_000 else null

    fun open(version: Long, blockSamples: Int): Stream = Stream(version, blockSamples).also { stream = it }

    fun seal() {
        stream?.seal()
        stream = null
    }

    fun next(): ChannelChunk? = pending.peek()

    fun delivered(chunk: ChannelChunk) {
        check(pending.poll() == chunk)
    }

    inner class Stream(private val version: Long, blockSamples: Int) {
        private val id = UUID.randomUUID().toString().replace("-", "")
        private val buffer = ByteBuffer.allocate(blockSamples * 2).order(ByteOrder.LITTLE_ENDIAN)
        private var sequence = 0L
        private var start = 0L
        private var end = 0L
        private var sealed = false

        @Synchronized
        fun append(samples: ShortArray, count: Int, at: Long) {
            if (sealed) return
            for (index in 0 until count) {
                if (buffer.position() == 0) start = at + index * 62_500L
                buffer.putShort(samples[index])
                end = at + (index + 1) * 62_500L
                if (!buffer.hasRemaining()) emit(false)
            }
        }

        @Synchronized
        fun seal() {
            if (sealed) return
            sealed = true
            if (sequence > 0 || buffer.position() > 0) emit(true)
        }

        private fun emit(final: Boolean) {
            val (anchor, instant) = checkNotNull(clock)
            val first = if (buffer.position() == 0) end else start
            val pcm = buffer.array().copyOf(buffer.position())
            pending.offer(ChannelChunk(UUID.randomUUID().toString(), version, id, sequence++,
                instant.plusNanos(first - anchor), instant.plusNanos(end - anchor), final, pcm))
            buffer.clear()
        }
    }
}
