package br.ufg.towerai

import android.os.SystemClock
import com.rabbitmq.client.AMQP
import com.rabbitmq.client.Connection
import com.rabbitmq.client.Channel as RabbitChannel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.time.Instant
import java.util.UUID
import java.util.concurrent.atomic.AtomicLong

internal data class RoomMember(val device: String, val name: String, val available: Boolean)
internal data class RoomTurn(val token: TurnToken, val device: String, val phase: String)
internal data class RoomSnapshot(
    val version: Long, val state: String, val members: List<RoomMember>, val turn: RoomTurn?,
    val multichannel: Boolean = false, val blockSamples: Int = 96_000,
)
internal data class VoicePrompt(val id: String, val turn: TurnToken, val version: Long, val reason: String,
                                val candidates: List<RoomMember>, val expires: Instant)
internal data class CaptureQuality(val condition: String, val count: Int, val version: Long, val expires: Instant)
internal data class MinutesStatus(val stage: String, val reason: String?, val version: Long, val complete: Boolean?,
                                  val losses: List<String>)
private data class SensedSample(
    val reading: AmbientReading,
    val version: Long,
    val time: Instant,
    val sequence: Long,
    val active: Boolean,
)

internal class RoomSession(
    private val room: JoinedRoom,
    private val connection: Connection,
    private val audio: AudioSpool = AudioSpool(),
    private val multichannel: MultichannelCapture = MultichannelCapture(),
) {
    private val session = UUID.randomUUID().toString()
    private val authorization = TurnAuthorization(session, SystemClock::elapsedRealtime)
    private val actions = Channel<JSONObject>(16)
    private val state = MutableStateFlow<RoomSnapshot?>(null)
    val snapshot = state.asStateFlow()
    private val failure = MutableStateFlow<String?>(null)
    val feedback = failure.asStateFlow()
    private val transcriptFeed = TranscriptFeed()
    val transcript = transcriptFeed.state
    val drainedTurns = transcriptFeed.drainedTurns
    private var historyRequest: String? = null
    private val pendingVoice = MutableStateFlow<VoicePrompt?>(null)
    val voicePrompt = pendingVoice.asStateFlow()
    private val currentQuality = MutableStateFlow<CaptureQuality?>(null)
    val quality = currentQuality.asStateFlow()
    private val finalization = MutableStateFlow<MinutesStatus?>(null)
    val minutes = finalization.asStateFlow()
    private val sensed = Channel<SensedSample>(Channel.CONFLATED)
    private val sampleSequence = AtomicLong()


    private fun sample(reading: AmbientReading, version: Long, active: Boolean) {
        sensed.trySend(SensedSample(reading, version, Instant.now(), sampleSequence.getAndIncrement(), active))
    }

    fun command(action: String, view: RoomSnapshot, target: String? = null) {
        queueCommand(action, view, target, null)
    }

    fun replyVoice(prompt: VoicePrompt, target: String?, confirm: Boolean) {
        val view = state.value ?: return
        if (pendingVoice.value != prompt || !matchesPrompt(view, prompt)) return
        pendingVoice.value = null
        queueCommand(if (confirm) "CONFIRM_VOICE" else "CANCEL_VOICE", view, target, prompt.id)
    }

    private fun queueCommand(action: String, view: RoomSnapshot, target: String?, promptId: String?) {
        if (state.value != view) {
            failure.value = "O estado da sala mudou. Confira o turno atual."
            return
        }
        val message = envelope().put("action", action).put("actor_id", room.deviceId)
            .put("expected_room_version", view.version)
        if (target != null) message.put("target_device_id", target)
        if (promptId != null) message.put("clarification_id", promptId)
        view.turn?.let { message.put("expected_turn_id", it.token.id).put("expected_token_version", it.token.version) }
        if (!actions.trySend(message).isSuccess) failure.value = "Aguarde a sincronização da sala."
    }

    fun disconnected() {
        MicrophoneService.instance?.disarm()
        multichannel.seal()
        audio.sealSession(session)
        pendingVoice.value = null
        currentQuality.value = null
        finalization.value = null
        state.value = null
    }

    suspend fun run() = withContext(Dispatchers.IO) {
        try {
            connection.createChannel().use { audioChannel ->
                connection.createChannel().use { deliver ->
                    audioChannel.confirmSelect()
                    deliver.confirmSelect()
                    deliver.publish("room.command", envelope().put("action", "GET_STATE")
                        .put("actor_id", room.deviceId).put("expected_room_version", 0))
                    deliver.publish("room.command", requestHistory(0))
                    var nextHeartbeat = 0L
                    var lastAvailable: Boolean? = null
                    while (isActive && connection.isOpen) {
                        val now = SystemClock.elapsedRealtime()
                        val available = MicrophoneService.isAvailable.value
                        if (!MicrophoneService.isCapturing.value) {
                            authorization.clear()
                            audio.sealSession(session)
                            pendingVoice.value = null
                        }
                        if (pendingVoice.value?.expires?.isBefore(Instant.now()) == true) pendingVoice.value = null
                        if (currentQuality.value?.expires?.isBefore(Instant.now()) == true) currentQuality.value = null
                        if (now >= nextHeartbeat || available != lastAvailable) {
                            val message = envelope().put("device_id", room.deviceId)
                                .put("session_id", session).put("available", available).put("passive_capable", true)
                            authorization.current?.let {
                                message.put("turn_id", it.id).put("token_version", it.version)
                                    .put("last_produced_chunk_seq", audio.progress(it).produced)
                            }
                            val nonce = message.getString("message_id")
                            authorization.sent(nonce)
                            multichannel.sent(nonce)
                            deliver.publish("device.heartbeat", message, false)
                            lastAvailable = available
                            nextHeartbeat = now + 2_000
                        }
                        actions.tryReceive().getOrNull()?.let { deliver.publish("room.command", it) }
                        val event = deliver.basicGet("q.device.ctrl.${room.deviceId}", false)
                        if (event != null) {
                            val message = JSONObject(event.body.decodeToString())
                            if (message.optInt("schema_version") == 2 && message.optString("room_id") == room.roomId &&
                                message.optString("device_id") == room.deviceId) {
                                consume(message)?.let {
                                    deliver.publish(if (it.has("ack")) "device.ack" else "room.command", it)
                                }
                            }
                            deliver.basicAck(event.envelope.deliveryTag, false)
                        }
                        val live = deliver.basicGet("q.device.live.${room.deviceId}", false)
                        if (live != null) {
                            val message = runCatching { JSONObject(live.body.decodeToString()) }.getOrNull()
                            if (message?.optInt("schema_version") == 2 && message.optString("room_id") == room.roomId) {
                                if (message.optString("command") == "STT_DRAINED") {
                                    transcriptFeed.drain(message.getString("turn_id"))
                                } else transcriptLine(message)?.let(transcriptFeed::accept)
                            }
                            deliver.basicAck(live.envelope.deliveryTag, false)
                        }
                        val frame = audio.next(session, authorization.current)
                        val channelChunk = multichannel.next()
                        val sample = sensed.tryReceive().getOrNull()
                        val view = state.value
                        if (sample != null && view?.version == sample.version && view.state == "ACTIVE" &&
                            (if (sample.active) MicrophoneService.isCapturing.value && view.turn?.phase == "CURRENT"
                                && view.turn.device == room.deviceId
                            else MicrophoneService.isSensing.value && allowsSensing(view))) {
                            val reading = envelope().put("device_id", room.deviceId)
                                .put("session_id", session).put("room_version", sample.version)
                                .put("timestamp_utc", sample.time.toString()).put("sample_seq", sample.sequence)
                                .put("sensor_mode", if (sample.active) "ACTIVE_CAPTURE" else "PASSIVE_SENSING")
                                .put("rms_dbfs", sample.reading.dbfs).put("voice_activity_detected", sample.reading.speech)
                                .put("used_in_minutes", false)
                            if (room.sensorNetwork) reading.put("schema_version", 3)
                                .put("snr_db", sample.reading.snrDb).put("clipped_fraction", sample.reading.clippedFraction)
                            deliver.publish("sensing.ambient", reading, false)
                        }
                        if (channelChunk != null) {
                            audioChannel.publish(channelChunk)
                            multichannel.delivered(channelChunk)
                        } else if (frame != null) {
                            audio.attempt(frame, session)
                            audioChannel.publish(frame)
                        } else if (event == null && live == null) delay(50)
                    }
                }
            }
        } finally {
            disconnected()
        }
    }

    private fun RabbitChannel.publish(route: String, message: JSONObject, durable: Boolean = true) {
        val properties = AMQP.BasicProperties.Builder().deliveryMode(if (durable) 2 else 1)
            .messageId(message.getString("message_id")).contentType("application/json").build()
        basicPublish("tower.ingress.${room.deviceId}", route, properties, message.toString().toByteArray(Charsets.UTF_8))
        if (durable) waitForConfirmsOrDie(2_500)
    }

    private fun RabbitChannel.publish(chunk: ChannelChunk) {
        val headers = mapOf(
            "schema_version" to 4, "message_id" to chunk.id, "room_id" to room.roomId,
            "device_id" to room.deviceId, "room_version" to chunk.version, "stream_id" to chunk.stream,
            "chunk_seq" to chunk.sequence, "timestamp_utc" to chunk.start.toString(),
            "capture_end_utc" to chunk.end.toString(), "final" to chunk.final,
        )
        val properties = AMQP.BasicProperties.Builder().deliveryMode(2).messageId(chunk.id)
            .contentType("application/octet-stream").headers(headers).build()
        basicPublish("tower.ingress.${room.deviceId}", "audio.frame", properties, chunk.pcm)
        waitForConfirmsOrDie(2_500)
    }

    private fun RabbitChannel.publish(frame: AudioFrame) {
        val headers = mapOf(
            "schema_version" to 2, "message_id" to frame.id, "room_id" to room.roomId, "device_id" to room.deviceId,
            "turn_id" to frame.turn.id, "token_version" to frame.turn.version, "session_id" to frame.captureSession,
            "chunk_seq" to frame.sequence, "sample_offset" to frame.offset, "duration_ms" to frame.durationMs,
            "sample_rate" to 16000, "channels" to 1, "format" to "pcm_s16le", "final" to frame.final,
            "timestamp_utc" to frame.capturedAt,
        )
        val properties = AMQP.BasicProperties.Builder().deliveryMode(2).messageId(frame.id)
            .contentType("application/octet-stream").headers(headers).build()
        basicPublish("tower.ingress.${room.deviceId}", "audio.frame", properties, frame.pcm)
        // Broker confirmation leaves the frame buffered until the PostgreSQL receipt arrives.
        waitForConfirmsOrDie(2_500)
    }

    private suspend fun consume(message: JSONObject): JSONObject? {
        val command = message.getString("command")
        when (command) {
            "TRANSCRIPT_HISTORY" -> {
                if (message.optString("correlation_id") != historyRequest) return null
                historyRequest = null
                val entries = message.getJSONArray("segments")
                for (index in 0 until entries.length()) {
                    transcriptLine(entries.getJSONObject(index))?.let(transcriptFeed::accept)
                }
                if (message.getBoolean("more") && entries.length() > 0) {
                    return requestHistory(entries.getJSONObject(entries.length() - 1).getLong("final_sequence"))
                }
            }
            "ROOM_STATE" -> {
                val next = view(message.getJSONObject("snapshot"))
                if (next.version >= (state.value?.version ?: -1)) {
                    if (next.version != state.value?.version || !allowsSensing(next)) {
                        MicrophoneService.instance?.stopSensing()
                        sensed.tryReceive()
                    }
                    if (state.value?.multichannel == true && next.version != state.value?.version) {
                        MicrophoneService.instance?.stopCapture()
                        multichannel.seal()
                    }
                    state.value = next
                    if (next.multichannel && next.state == "ACTIVE" && !MicrophoneService.isCapturing.value) {
                        multichannel.deadline()?.let { captureChannel(next, it) }
                    }
                    pendingVoice.value?.let { if (!matchesPrompt(next, it)) pendingVoice.value = null }
                    if (currentQuality.value?.version != next.version) currentQuality.value = null
                    next.turn?.takeIf { it.device == room.deviceId && it.phase == "CURRENT" }
                        ?.token?.takeIf { it == authorization.current }?.let(audio::activate)
                }
            }
            "CAPTURE_CLOCK" -> {
                val view = state.value ?: return null
                if (!view.multichannel || view.version != message.getLong("room_version") ||
                    session != message.optString("session_id")) return null
                val deadline = multichannel.sync(message.getString("correlation_id"),
                    Instant.parse(message.getString("timestamp_utc")),
                    Instant.parse(message.getString("clock_sent_utc"))) ?: return null
                if (view.state == "ACTIVE") captureChannel(view, deadline)
            }
            "MODE_PASSIVE_SENSING" -> {
                val version = message.getLong("room_version")
                if (state.value?.version != version || !allowsSensing(state.value) || authorization.current != null) return null
                val deadline = authorization.deadline(message.optString("session_id"), message.optString("correlation_id"),
                    message.optLong("lease_duration_ms")) ?: return null
                val service = MicrophoneService.instance ?: return null
                val meter = PassiveMeter { sample(it, version, active = false) }
                service.sense(deadline, meter::append)
            }
            "VOICE_PROMPT" -> {
                if (room.sensorNetwork) return null
                val items = message.getJSONArray("candidates")
                val candidates = (0 until items.length()).map { index ->
                    val item = items.getJSONObject(index)
                    RoomMember(item.getString("device_id"), item.getString("name"), item.getBoolean("available"))
                }
                val prompt = VoicePrompt(message.getString("clarification_id"),
                    TurnToken(message.getString("turn_id"), message.getLong("token_version")),
                    message.getLong("room_version"), message.getString("reason"), candidates,
                    Instant.parse(message.getString("expires_at")))
                state.value?.let { if (matchesPrompt(it, prompt)) pendingVoice.value = prompt }
            }
            "VOICE_FEEDBACK" -> {
                val current = state.value?.turn
                if (current?.device != room.deviceId || current.token.id != message.optString("turn_id") ||
                    state.value?.version != message.optLong("room_version")) return null
                failure.value = when (message.optString("reason")) {
                    "GIVEN_NAME_REQUIRED" -> "Diga o nome cadastrado completo, incluindo o nome composto."
                    "SURNAME_REQUIRED" -> "Diga também um sobrenome da pessoa."
                    "UNAVAILABLE" -> "A pessoa indicada está indisponível para falar."
                    else -> "Nome não encontrado. Diga um nome mais específico."
                }
            }
            "CAPTURE_QUALITY" -> {
                if (room.role != "COORDINATOR") return null
                val expires = Instant.parse(message.getString("expires_at"))
                if (expires.isAfter(Instant.now())) {
                    currentQuality.value = CaptureQuality(message.getString("condition"),
                        message.getInt("recent_passive_devices"), message.getLong("room_version"), expires)
                }
            }
            "MINUTES_STATUS" -> {
                val version = message.getLong("room_version")
                if (version < (state.value?.version ?: -1)) return null
                val gaps = message.optJSONArray("losses")
                val losses = (0 until (gaps?.length() ?: 0)).map { index ->
                    val item = checkNotNull(gaps).getJSONObject(index)
                    val turn = item.getLong("turn")
                    if (item.optString("cause") == "UNKNOWN_TAIL") "Turno $turn · trecho final de extensão desconhecida"
                    else "Turno $turn · frames ${item.getLong("first_seq")} a ${item.getLong("last_seq")} ausentes"
                }
                finalization.value = MinutesStatus(message.getString("status"),
                    message.optString("reason").takeUnless { it == "" || it == "null" }, version,
                    if (message.has("complete")) message.getBoolean("complete") else null, losses)
            }
            "room.command.result" -> {
                failure.value = when (message.optString("status")) {
                    "ACCEPTED" -> null
                    "STALE_STATE" -> "O estado da sala mudou. Confira o turno atual."
                    "TARGET_UNAVAILABLE" -> "O aparelho escolhido está indisponível."
                    else -> "A sala recusou essa ação."
                }
            }
            "GRANT_TOKEN", "RENEW_TOKEN" -> {
                val token = TurnToken(message.getString("turn_id"), message.getLong("token_version"))
                val renewal = command == "RENEW_TOKEN"
                val service = MicrophoneService.instance ?: return null
                val deadline = authorization.authorize(token, message.optString("session_id"),
                    message.optString("correlation_id"), message.optLong("lease_duration_ms"), renewal) ?: return null
                val ready = if (renewal) service.renew(deadline) else {
                    audio.open(token, session)
                    val meter = if (room.sensorNetwork) PassiveMeter { reading ->
                        state.value?.let { sample(reading, it.version, active = true) }
                    } else null
                    service.capture(deadline) { samples, count ->
                        audio.append(token, samples, count)
                        meter?.append(samples, count)
                    }
                }
                if (!ready || SystemClock.elapsedRealtime() >= deadline) {
                    authorization.clear()
                    service.disarm()
                    return null
                }
                if (!renewal) return ack(token, "ACK_ACTIVE", message.getString("message_id"))
            }
            "REVOKE_TOKEN" -> {
                val token = TurnToken(message.getString("turn_id"), message.getLong("token_version"))
                if (authorization.revoke(token) && MicrophoneService.isCapturing.value) {
                    MicrophoneService.instance?.stopCapture()
                }
                pendingVoice.value = null
                audio.seal(token)
                val progress = audio.progress(token)
                return ack(token, "ACK_REVOKED", message.getString("correlation_id"))
                    .put("last_attempted_chunk_seq", progress.attempted)
                    .put("last_produced_chunk_seq", progress.produced)
                    .put("last_durably_admitted_contiguous_seq", progress.through)
                    .put("capture_history_available", progress.known)
            }
            "AUDIO_ADMISSION" -> {
                val token = TurnToken(message.getString("turn_id"), message.getLong("token_version"))
                if (message.optString("status") in setOf("ADMITTED", "ALREADY_ADMITTED")) {
                    audio.admitted(token, message.getLong("chunk_seq"),
                        message.getLong("last_durably_admitted_contiguous_seq"))
                }
            }
            "TURN_RECEIPT" -> {
                val token = TurnToken(message.getString("turn_id"), message.getLong("token_version"))
                val missing = message.getJSONArray("gaps")
                val gaps = (0 until missing.length()).map {
                    val limits = missing.getJSONArray(it)
                    limits.getLong(0)..limits.getLong(1)
                }
                audio.reconcile(token, message.getLong("last_durably_admitted_contiguous_seq"), gaps)
            }
        }
        return null
    }

    private suspend fun captureChannel(view: RoomSnapshot, deadline: Long) {
        val service = MicrophoneService.instance ?: return
        if (service.renew(deadline)) return
        multichannel.seal()
        val stream = multichannel.open(view.version, view.blockSamples)
        if (!service.captureChannel(deadline, stream::append)) {
            service.stopCapture()
            multichannel.seal()
        }
    }

    private fun matchesPrompt(view: RoomSnapshot, prompt: VoicePrompt): Boolean =
        view.version == prompt.version && view.state == "ACTIVE" && view.turn?.device == room.deviceId &&
            view.turn.phase == "CURRENT" && view.turn.token == prompt.turn && prompt.expires.isAfter(Instant.now())

    private fun allowsSensing(view: RoomSnapshot?): Boolean = view?.state == "ACTIVE" && view.turn?.device != room.deviceId

    private fun requestHistory(after: Long): JSONObject = envelope().put("action", "GET_TRANSCRIPT")
        .put("actor_id", room.deviceId).put("after_final_sequence", after)
        .also { historyRequest = it.getString("message_id") }

    private fun transcriptLine(data: JSONObject): TranscriptLine? = runCatching {
        val status = data.getString("status")
        if (status !in setOf("PARTIAL", "FINAL")) return null
        TranscriptLine(data.getString("turn_id"), data.getLong("token_version"), data.getString("segment_id"),
            data.getLong("revision"), data.getString("speaker"), data.getString("text"), data.getLong("start_ms"),
            data.optLong("source_end_ms", data.getLong("end_ms")), status == "FINAL")
    }.getOrNull()

    private fun ack(token: TurnToken, action: String, correlation: String) = envelope()
        .put("device_id", room.deviceId).put("ack", action).put("turn_id", token.id)
        .put("token_version", token.version).put("correlation_id", correlation)

    private fun envelope() = JSONObject().put("schema_version", 2).put("message_id", UUID.randomUUID().toString())
        .put("room_id", room.roomId).put("timestamp_utc", Instant.now().toString())

    private fun view(data: JSONObject): RoomSnapshot {
        val entries = data.getJSONArray("members")
        val members = (0 until entries.length()).map { index ->
            val item = entries.getJSONObject(index)
            RoomMember(item.getString("device_id"), item.getString("name"), item.getBoolean("available"))
        }
        val turn = data.optJSONObject("turn")?.let {
            RoomTurn(TurnToken(it.getString("turn_id"), it.getLong("token_version")),
                it.getString("device_id"), it.getString("phase"))
        }
        return RoomSnapshot(data.getLong("room_version"), data.getString("state"), members, turn,
            data.optBoolean("multichannel"), data.optInt("capture_block_samples", 96_000).coerceIn(16_000, 96_000))
    }
}
