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

internal data class RoomMember(val device: String, val name: String, val available: Boolean)
internal data class RoomTurn(val token: TurnToken, val device: String, val phase: String)
internal data class RoomSnapshot(val version: Long, val state: String, val members: List<RoomMember>, val turn: RoomTurn?)

internal class RoomSession(
    private val room: JoinedRoom,
    private val connection: Connection,
    private val audio: AudioSpool = AudioSpool(),
) {
    private val session = UUID.randomUUID().toString()
    private val authorization = TurnAuthorization(session, SystemClock::elapsedRealtime)
    private val actions = Channel<JSONObject>(16)
    private val state = MutableStateFlow<RoomSnapshot?>(null)
    val snapshot = state.asStateFlow()
    private val failure = MutableStateFlow<String?>(null)
    val feedback = failure.asStateFlow()

    fun command(action: String, view: RoomSnapshot, target: String? = null) {
        if (state.value != view) {
            failure.value = "O estado da sala mudou. Confira o turno atual."
            return
        }
        val message = envelope().put("action", action).put("actor_id", room.deviceId)
            .put("expected_room_version", view.version)
        if (target != null) message.put("target_device_id", target)
        view.turn?.let { message.put("expected_turn_id", it.token.id).put("expected_token_version", it.token.version) }
        if (!actions.trySend(message).isSuccess) failure.value = "Aguarde a sincronização da sala."
    }

    fun disconnected() {
        MicrophoneService.instance?.disarm()
        audio.sealSession(session)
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
                    var nextHeartbeat = 0L
                    var lastAvailable: Boolean? = null
                    while (isActive && connection.isOpen) {
                        val now = SystemClock.elapsedRealtime()
                        val available = MicrophoneService.isAvailable.value
                        if (!MicrophoneService.isCapturing.value) {
                            authorization.clear()
                            audio.sealSession(session)
                        }
                        if (now >= nextHeartbeat || available != lastAvailable) {
                            val message = envelope().put("device_id", room.deviceId)
                                .put("session_id", session).put("available", available)
                            authorization.current?.let {
                                message.put("turn_id", it.id).put("token_version", it.version)
                                    .put("last_produced_chunk_seq", audio.progress(it).produced)
                            }
                            authorization.sent(message.getString("message_id"))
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
                                consume(message)?.let { deliver.publish("device.ack", it) }
                            }
                            deliver.basicAck(event.envelope.deliveryTag, false)
                        }
                        val frame = audio.next(session, authorization.current)
                        if (frame != null) {
                            audio.attempt(frame, session)
                            audioChannel.publish(frame)
                        } else if (event == null) delay(50)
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
            "ROOM_STATE" -> {
                val next = view(message.getJSONObject("snapshot"))
                if (next.version >= (state.value?.version ?: -1)) {
                    state.value = next
                    next.turn?.takeIf { it.device == room.deviceId && it.phase == "CURRENT" }
                        ?.token?.takeIf { it == authorization.current }?.let(audio::activate)
                }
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
                    service.capture(deadline) { samples, count -> audio.append(token, samples, count) }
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
                if (authorization.revoke(token)) MicrophoneService.instance?.stopCapture()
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
        return RoomSnapshot(data.getLong("room_version"), data.getString("state"), members, turn)
    }
}
