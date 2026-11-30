package br.ufg.towerai

import android.os.Bundle
import android.util.Base64
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Rule
import org.junit.Test
import java.util.UUID
import java.util.concurrent.ConcurrentLinkedQueue

class TranscriptionRenderTest {
    @get:Rule val compose = createComposeRule()

    @Test
    fun drawsPartialsFromTheBrokerAndRecoversFinalsOnReconnect() = runBlocking {
        val args = InstrumentationRegistry.getArguments()
        val origin = args.getString("towerOrigin").orEmpty()
        val ca = args.getString("towerCa").orEmpty()
        val roomId = args.getString("towerRoomId").orEmpty()
        val key = args.getString("towerJoinKey").orEmpty()
        val count = args.getString("towerTurns")?.toIntOrNull() ?: 1
        assumeTrue(origin.isNotBlank() && ca.isNotBlank() && roomId.isNotBlank() && key.isNotBlank())
        val client = IngressClient(origin, IngressClient.certificate(Base64.decode(ca, Base64.DEFAULT)))
        val profile = checkNotNull(Profile.fromInput("Bruno", "Silva"))
        val room = client.join(profile, roomId, key, UUID.randomUUID().toString())
        val drawn = ConcurrentLinkedQueue<String>()
        val seen = mutableSetOf<Pair<String, Long>>()
        val finals = client.connect(room).use { connection ->
            val control = RoomSession(room, connection)
            compose.setContent {
                val lines by control.transcript.collectAsState()
                MaterialTheme {
                    Column(Modifier.drawWithContent {
                        drawContent()
                        for (line in lines) {
                            if (!line.final && seen.add(line.turnId to line.revision)) {
                                drawn.add("${line.tokenVersion} ${line.revision} ${line.sourceEndMs} ${System.currentTimeMillis()}")
                            }
                        }
                    }) {
                        TranscriptPanel(lines)
                    }
                }
            }
            val transport = launch(Dispatchers.IO) { control.run() }
            try {
                compose.waitUntil(110_000) {
                    control.snapshot.value?.state == "FINALIZING" &&
                        control.drainedTurns.value.size == count &&
                        control.transcript.value.filter { it.final }.map { it.turnId }.distinct().size == count
                }
                control.transcript.value.filter { it.final }
            } finally {
                transport.cancelAndJoin()
            }
        }
        assertTrue(drawn.isNotEmpty())
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        for (item in drawn) {
            instrumentation.sendStatus(2, Bundle().apply { putString("tower_metric", item) })
        }
        client.connect(room).use { connection ->
            val rejoined = RoomSession(room, connection)
            val transport = launch(Dispatchers.IO) { rejoined.run() }
            try {
                compose.waitUntil(10_000) { finals == rejoined.transcript.value.filter { it.final } }
            } finally {
                transport.cancelAndJoin()
            }
        }
    }
}
