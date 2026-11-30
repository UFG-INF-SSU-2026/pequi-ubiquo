package br.ufg.towerai

import android.os.SystemClock
import com.rabbitmq.client.AMQP
import com.rabbitmq.client.Connection
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.time.Instant
import java.util.UUID

internal data class RoomMember(val device: String, val name: String, val available: Boolean)
internal data class RoomTurn(val token: TurnToken, val device: String, val phase: String)
internal data class RoomSnapshot(val version: Long, val state: String, val members: List<RoomMember>, val turn: RoomTurn?)

internal class RoomSession(private val room: JoinedRoom, private val connection: Connection) {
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
        state.value = null
    }

    suspend fun run() = withContext(Dispatchers.IO) {
        try {
            connection.createChannel().use { listen ->
                connection.createChannel().use { deliver ->
                    deliver.confirmSelect()
                    fun publish(route: String, message: JSONObject, durable: Boolean = true) {
                        val properties = AMQP.BasicProperties.Builder().deliveryMode(if (durable) 2 else 1)
                            .messageId(message.getString("message_id")).contentType("application/json").build()
                        deliver.basicPublish("tower.ingress.${room.deviceId}", route, properties,
                            message.toString().toByteArray(Charsets.UTF_8))
                        if (durable) deliver.waitForConfirmsOrDie(2_500)
                    }
                    publish("room.command", envelope().put("action", "GET_STATE")
                        .put("actor_id", room.deviceId).put("expected_room_version", 0))
                    var nextHeartbeat = 0L
                    var lastAvailable: Boolean? = null
                    while (connection.isOpen) {
                        val now = SystemClock.elapsedRealtime()
                        val available = MicrophoneService.isAvailable.value
                        if (!MicrophoneService.isCapturing.value) authorization.clear()
                        if (now >= nextHeartbeat || available != lastAvailable) {
                            val message = envelope().put("device_id", room.deviceId)
                                .put("session_id", session).put("available", available)
                            authorization.current?.let {
                                message.put("turn_id", it.id).put("token_version", it.version)
                            }
                            authorization.sent(message.getString("message_id"))
                            publish("device.heartbeat", message, false)
                            lastAvailable = available
                            nextHeartbeat = now + 2_000
                        }
                        actions.tryReceive().getOrNull()?.let { publish("room.command", it) }
                        val event = listen.basicGet("q.device.ctrl.${room.deviceId}", false)
                        if (event != null) {
                            val message = JSONObject(event.body.decodeToString())
                            if (message.optInt("schema_version") == 2 && message.optString("room_id") == room.roomId &&
                                message.optString("device_id") == room.deviceId) {
                                consume(message)?.let { publish("device.ack", it) }
                            }
                            listen.basicAck(event.envelope.deliveryTag, false)
                        } else delay(50)
                    }
                }
            }
        } finally {
            disconnected()
        }
    }

    private suspend fun consume(message: JSONObject): JSONObject? {
        val command = message.getString("command")
        when (command) {
            "ROOM_STATE" -> {
                val next = view(message.getJSONObject("snapshot"))
                if (next.version >= (state.value?.version ?: -1)) state.value = next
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
                val ready = if (renewal) service.renew(deadline) else service.capture(deadline)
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
                return ack(token, "ACK_REVOKED", message.getString("correlation_id"))
                    .put("last_attempted_chunk_seq", -1)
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
