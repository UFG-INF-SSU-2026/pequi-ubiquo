package br.ufg.towerai

import android.Manifest
import android.content.Intent
import android.util.Base64
import androidx.core.content.ContextCompat
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import com.rabbitmq.client.MessageProperties
import com.rabbitmq.client.AlreadyClosedException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeoutOrNull

class IngressConnectionTest {
    @Test
    fun fourSensorMeetingWithAutomaticSource() = runBlocking {
        val args = InstrumentationRegistry.getArguments()
        val origin = args.getString("towerOrigin").orEmpty()
        val ca = args.getString("towerCa").orEmpty()
        val pairing = args.getString("towerPairingCode").orEmpty()
        val code = args.getString("towerJoinKey").orEmpty()
        assumeTrue(origin.isNotBlank() && ca.isNotBlank() && (pairing.isNotBlank() || code.isNotBlank()))
        val host = pairing.isNotBlank()
        val client = IngressClient(origin, IngressClient.certificate(Base64.decode(ca, Base64.DEFAULT)))
        val request = java.util.UUID.randomUUID().toString()
        val room = if (host) client.createSensorRoom(request, client.pairHost(pairing), null)
            else client.joinSensorRoom(code, request)
        assertEquals(host, room.role == "COORDINATOR")
        val deviceTest = InstrumentationRegistry.getInstrumentation()
        deviceTest.uiAutomation.grantRuntimePermission(deviceTest.targetContext.packageName, Manifest.permission.RECORD_AUDIO)
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                ContextCompat.startForegroundService(activity, Intent(activity, MicrophoneService::class.java))
            }
            withSession(client, room, AudioSpool()) { session ->
                if (host) {
                    val ready = await(session, "quatro sensores disponíveis") { view ->
                        view.members.count { it.available } == 4
                    }
                    session.command("START", ready)
                    awaitSpeaking(session, room, -1)
                    delay(26_000)
                    session.command("END", checkNotNull(session.snapshot.value))
                }
                val closed = withTimeoutOrNull(70_000) {
                    while (session.snapshot.value?.state != "CLOSED") delay(100)
                    true
                }
                assertTrue("A sala deve concluir a ata", closed == true)
            }
        }
    }

    @Test
    fun joinsRabbitWithTheCertificateIssuedToTheKeystoreKey() {
        val args = InstrumentationRegistry.getArguments()
        val origin = args.getString("towerOrigin").orEmpty()
        val ca = args.getString("towerCa").orEmpty()
        val code = args.getString("towerPairingCode").orEmpty()
        val role = args.getString("towerRole") ?: "COORDINATOR"
        val participant = role == "PARTICIPANT"
        val roomId = args.getString("towerRoomId").orEmpty()
        val key = args.getString("towerJoinKey").orEmpty()
        assumeTrue(origin.isNotBlank() && ca.isNotBlank() && (code.isNotBlank() || participant))
        val profile = if (participant) Profile.fromInput("Ana", "Lima") else Profile.fromInput("Maria Eduarda", "Oliveira Costa")
        val client = IngressClient(origin, IngressClient.certificate(Base64.decode(ca, Base64.DEFAULT)))
        val identity = checkNotNull(profile)
        val room = if (participant) {
            client.join(identity, roomId, key, "ta05-participant")
        } else {
            client.create(identity, "ta05-coordinator", client.pair(identity, code))
        }
        assertEquals(role, room.role)
        val finish = args.getString("towerFinish")
        if (finish == "meeting" || finish == "solo") {
            meeting(client, room, solo = finish == "solo")
            return
        }
        val connection = client.connect(room)
        try {
            connection.createChannel().use { channel ->
                channel.confirmSelect()
                channel.basicPublish(
                    "tower.ingress.${room.deviceId}", "room.command",
                    MessageProperties.PERSISTENT_BASIC, "ta05".toByteArray(),
                )
                channel.waitForConfirmsOrDie(5_000)
                when (args.getString("towerFinish")) {
                    "release" -> {
                        val deadline = android.os.SystemClock.elapsedRealtime() + 30_000
                        var released = false
                        while (!released && android.os.SystemClock.elapsedRealtime() < deadline) {
                            val message = channel.basicGet("q.device.ctrl.${room.deviceId}", true)
                            released = message?.body?.decodeToString() == "ta05-finish"
                            if (!released) Thread.sleep(100)
                        }
                        assertTrue("A bancada deve liberar o coordenador depois de observar as duas conexões", released)
                    }
                    "revoke" -> {
                        val deadline = android.os.SystemClock.elapsedRealtime() + 30_000
                        while (connection.isOpen && android.os.SystemClock.elapsedRealtime() < deadline) Thread.sleep(100)
                        assertFalse("A conexão revogada deve fechar", connection.isOpen)
                    }
                }
            }
        } catch (error: AlreadyClosedException) {
            // Revocation can close the channel between the state check and its cleanup.
            if (args.getString("towerFinish") != "revoke" || connection.isOpen) throw error
        } finally {
            if (connection.isOpen) connection.close()
        }
        if (args.getString("towerFinish") == "revoke") {
            val attempt = runCatching { client.connect(room) }
            attempt.getOrNull()?.abort()
            assertTrue("A identidade revogada não deve reconectar", attempt.isFailure)
        }
    }

    private fun meeting(client: IngressClient, room: JoinedRoom, solo: Boolean) = runBlocking {
        val tests = InstrumentationRegistry.getInstrumentation()
        tests.uiAutomation.grantRuntimePermission(tests.targetContext.packageName, Manifest.permission.RECORD_AUDIO)
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            fun arm() = scenario.onActivity { activity ->
                ContextCompat.startForegroundService(activity, Intent(activity, MicrophoneService::class.java))
            }
            val audio = AudioSpool()
            arm()
            if (solo) {
                withSession(client, room, audio) { control ->
                    val initial = await(control, "coordenador disponível") {
                        it.members.singleOrNull()?.available == true
                    }
                    control.command("START", initial)
                    awaitSpeaking(control, room, -1)
                    delay(1200)
                    control.command("PAUSE", checkNotNull(control.snapshot.value))
                    await(control, "sala pausada sem titular") { it.state == "PAUSED" && it.turn == null }
                    assertFalse(MicrophoneService.isCapturing.value)
                }
            } else if (room.role == "COORDINATOR") {
                withSession(client, room, audio) { control ->
                    val initial = await(control, "dois microfones habilitados") {
                        it.members.count { member -> member.available } == 2
                    }
                    control.command("START", initial)
                    val first = awaitSpeaking(control, room, -1)
                    val target = first.members.single { it.device != room.deviceId }
                    delay(3800) // Allow the observing APK to publish a one-second passive reading.
                    control.command("HANDOFF", checkNotNull(control.snapshot.value), target.device)
                    await(control, "primeiro turno do participante") { it.turn?.device == target.device }
                    val recovered = await(control, "participante reconectado sem turno") {
                        it.state == "ACTIVE" && it.turn == null && it.members.any { m -> m.device == target.device && m.available }
                    }
                    control.command("HANDOFF", recovered, target.device)
                    awaitSpeaking(control, room, checkNotNull(first.turn).token.version)
                    delay(720)
                    val stopped = try {
                        tests.uiAutomation.executeShellCommand("input keyevent KEYCODE_SLEEP").close()
                        await(control, "parada após bloquear a tela") { it.state == "ACTIVE" && it.turn == null }.also {
                            assertFalse(MicrophoneService.isCapturing.value)
                        }
                    } finally {
                        tests.uiAutomation.executeShellCommand("input keyevent KEYCODE_WAKEUP").close()
                        tests.uiAutomation.executeShellCommand("wm dismiss-keyguard").close()
                    }
                    delay(400)
                    assertEquals(stopped, control.snapshot.value)
                    control.command("END", stopped)
                    awaitFinalizing(control)
                }
            } else {
                val interrupted = withSession(client, room, audio) { control ->
                    val turn = checkNotNull(awaitSpeaking(control, room, -1).turn).token
                    delay(780)
                    turn
                }
                assertFalse(MicrophoneService.isCapturing.value)
                arm()
                withSession(client, room, audio) { control ->
                    val second = awaitSpeaking(control, room, interrupted.version)
                    delay(790)
                    control.command("RELEASE_TURN", checkNotNull(control.snapshot.value).also {
                        assertEquals(second.turn, it.turn)
                    })
                    awaitFinalizing(control)
                }
            }
        }
    }

    private suspend fun <T> withSession(
        client: IngressClient, room: JoinedRoom, audio: AudioSpool, block: suspend (RoomSession) -> T,
    ): T = client.connect(room).use { connection ->
        val control = RoomSession(room, connection, audio)
        coroutineScope {
            val transport = launch { control.run() }
            try {
                block(control)
            } finally {
                transport.cancelAndJoin()
            }
        }
    }

    private suspend fun awaitFinalizing(control: RoomSession) {
        await(control, "dreno após finalização") { it.state == "FINALIZING" && it.turn == null }
        assertFalse(MicrophoneService.isCapturing.value)
        delay(500)
    }

    private suspend fun awaitSpeaking(control: RoomSession, room: JoinedRoom, after: Long) =
        await(control, "${room.role} assume turno após versão $after") { view ->
            val turn = view.turn
            turn != null && turn.token.version > after && turn.device == room.deviceId &&
                turn.phase == "CURRENT" && MicrophoneService.isCapturing.value
        }

    private suspend fun await(control: RoomSession, stage: String, predicate: (RoomSnapshot) -> Boolean): RoomSnapshot =
        withTimeoutOrNull(25_000) {
            var view = control.snapshot.value
            while (view == null || !predicate(view)) {
                delay(30)
                view = control.snapshot.value
            }
            view
        } ?: error("$stage · ${control.snapshot.value} · microfone=${MicrophoneService.isCapturing.value} · ${control.feedback.value}")
}
