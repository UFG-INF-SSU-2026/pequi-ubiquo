package br.ufg.towerai

import java.time.Instant
import java.util.UUID

internal class AudioFrame(
    val turn: TurnToken,
    val captureSession: String,
    val sequence: Long,
    val pcm: ByteArray,
) {
    val id: String = UUID.randomUUID().toString()
    val capturedAt: String = Instant.now().toString()
    val offset: Long get() = sequence * FRAME_SAMPLES
    val final: Boolean get() = pcm.size < FRAME_SAMPLES * 2
    val durationMs: Int get() = (pcm.size + 31) / 32
    var liveAttempt: String? = null
    var replayAttempt: String? = null
}

internal data class AudioProgress(val attempted: Long, val produced: Long, val through: Long, val known: Boolean)

private const val FRAME_SAMPLES = 8000

/** Bounded PCM and progress ledger, shared across connections to the same room. */
internal class AudioSpool(private val capacity: Int = 32) {
    private class Track(val token: TurnToken, val captureSession: String) {
        var enabled = false
        var sealed = false
        var used = 0
        var next = 0L
        var attempted = -1L
        var through = -1L
        var gaps: List<LongRange>? = null
    }

    private val tracks = LinkedHashMap<TurnToken, Track>()
    private val frames = ArrayDeque<AudioFrame>()
    private val staging = ByteArray(FRAME_SAMPLES * 2)
    private var active: Track? = null

    @Synchronized
    fun open(token: TurnToken, session: String) {
        active?.let { seal(it.token) }
        val track = Track(token, session)
        tracks[token] = track
        active = track
        if (tracks.size > 16) {
            val oldest = tracks.keys.first()
            tracks.remove(oldest)
            frames.removeAll { it.turn == oldest }
        }
    }

    @Synchronized
    fun activate(token: TurnToken) {
        active?.takeIf { it.token == token }?.enabled = true
    }

    @Synchronized
    fun append(token: TurnToken, samples: ShortArray, count: Int) {
        val track = active?.takeIf { it.token == token && it.enabled } ?: return
        for (index in 0 until count) {
            val sample = samples[index].toInt()
            staging[track.used++] = sample.toByte()
            staging[track.used++] = (sample shr 8).toByte()
            if (track.used == staging.size) emit(track)
        }
    }

    @Synchronized
    fun seal(token: TurnToken) {
        val track = active?.takeIf { it.token == token } ?: return
        if (track.used > 0) emit(track)
        track.sealed = true
        active = null
    }

    @Synchronized
    fun sealSession(session: String) {
        active?.takeIf { it.captureSession == session }?.let { seal(it.token) }
    }

    @Synchronized
    fun progress(token: TurnToken): AudioProgress {
        val track = tracks[token] ?: return AudioProgress(-1, -1, -1, false)
        return AudioProgress(track.attempted, track.next - 1, track.through, true)
    }

    @Synchronized
    fun next(session: String, live: TurnToken?): AudioFrame? = frames.firstOrNull { frame ->
        val track = tracks.getValue(frame.turn)
        val gaps = track.gaps
        if (gaps != null) {
            frame.replayAttempt != session && gaps.any { frame.sequence in it }
        } else {
            !track.sealed && frame.turn == live && frame.liveAttempt != session
        }
    }

    @Synchronized
    fun attempt(frame: AudioFrame, session: String) {
        val track = tracks.getValue(frame.turn)
        if (track.gaps == null) {
            frame.liveAttempt = session
            track.attempted = maxOf(track.attempted, frame.sequence)
        } else {
            frame.replayAttempt = session
        }
    }

    @Synchronized
    fun admitted(token: TurnToken, sequence: Long, through: Long) {
        tracks[token]?.let { it.through = maxOf(it.through, through) }
        frames.removeAll { it.turn == token && (it.sequence == sequence || it.sequence <= through) }
    }

    @Synchronized
    fun reconcile(token: TurnToken, through: Long, gaps: List<LongRange>) {
        val track = tracks[token] ?: return
        seal(token)
        track.through = maxOf(track.through, through)
        track.gaps = gaps
        frames.removeAll { it.turn == token && (it.sequence <= through || gaps.none { gap -> it.sequence in gap }) }
    }

    private fun emit(track: Track) {
        if (frames.size == capacity) frames.removeFirst()
        frames.addLast(AudioFrame(track.token, track.captureSession, track.next++, staging.copyOf(track.used)))
        track.used = 0
    }
}
