package br.ufg.towerai

import android.util.Base64
import androidx.test.platform.app.InstrumentationRegistry
import com.rabbitmq.client.MessageProperties
import org.junit.Assert.assertEquals
import org.junit.Assume.assumeTrue
import org.junit.Test

class IngressConnectionTest {
    @Test
    fun joinsRabbitWithTheCertificateIssuedToTheKeystoreKey() {
        val args = InstrumentationRegistry.getArguments()
        val origin = args.getString("towerOrigin").orEmpty()
        val ca = args.getString("towerCa").orEmpty()
        val code = args.getString("towerPairingCode").orEmpty()
        assumeTrue(origin.isNotBlank() && ca.isNotBlank() && code.isNotBlank())
        val profile = checkNotNull(Profile.fromInput("Maria Eduarda", "Oliveira Costa"))
        val client = IngressClient(origin, IngressClient.certificate(Base64.decode(ca, Base64.DEFAULT)))
        val paired = client.pair(profile, code)
        val room = client.create(profile, "ta05-android", paired)
        assertEquals("COORDINATOR", room.role)
        client.connect(room).use { connection ->
            connection.createChannel().use { channel ->
                channel.confirmSelect()
                channel.basicPublish(
                    "tower.ingress.${room.deviceId}", "room.command",
                    MessageProperties.PERSISTENT_BASIC, "ta05".toByteArray(),
                )
                channel.waitForConfirmsOrDie(5_000)
            }
        }
    }
}
