package br.ufg.towerai

import android.util.Base64
import com.rabbitmq.client.Connection
import com.rabbitmq.client.ConnectionFactory
import com.rabbitmq.client.DefaultSaslConfig
import org.bouncycastle.asn1.x500.X500Name
import org.bouncycastle.operator.jcajce.JcaContentSignerBuilder
import org.bouncycastle.pkcs.jcajce.JcaPKCS10CertificationRequestBuilder
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.net.Socket
import java.net.URI
import java.security.KeyStore
import java.security.Principal
import java.security.PrivateKey
import java.security.cert.CertificateFactory
import java.security.cert.X509Certificate
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.SSLEngine
import javax.net.ssl.TrustManagerFactory
import javax.net.ssl.X509ExtendedKeyManager

internal class IngressError(val code: String) : Exception(code)

internal class JoinedRoom(
    val roomId: String,
    val deviceId: String,
    val role: String,
    val joinKey: String?,
    val historyKey: String?,
    val address: URI,
    val vhost: String,
    val certificates: Array<X509Certificate>,
    val sensorNetwork: Boolean = false,
)

internal class IngressClient(origin: String, private val ca: X509Certificate) {
    private val server = endpoint(origin, "https")

    fun pair(profile: Profile, code: String): Array<X509Certificate> {
        val request = body(profile).put("pairing_code", code)
        return responseChain(post("/v2/coordinator/pairing/redeem", request))
    }

    fun create(profile: Profile, requestId: String, coordinator: Array<X509Certificate>): JoinedRoom {
        val request = body(profile).put("capture_notice_acknowledged", true)
        return room(post("/v2/rooms", request, requestId, coordinator))
    }

    fun join(profile: Profile, roomId: String, joinKey: String, requestId: String): JoinedRoom {
        require(Regex("[a-f0-9]{32}").matches(roomId))
        val request = body(profile).put("join_key", joinKey).put("capture_notice_acknowledged", true)
        return room(post("/v2/rooms/$roomId/join", request, requestId))
    }

    fun pairHost(code: String): Array<X509Certificate> = responseChain(
        post("/v3/host/pair", JSONObject().put("csr_pem", csr()).put("pairing_code", code)),
    )

    fun createSensorRoom(requestId: String, chain: Array<X509Certificate>, durationSeconds: Int?): JoinedRoom {
        val request = sensorBody()
        durationSeconds?.let { request.put("duration_seconds", it) }
        return room(post("/v3/rooms", request, requestId, chain), sensorNetwork = true)
    }

    fun joinSensorRoom(code: String, requestId: String): JoinedRoom = room(
        post("/v3/rooms/join", sensorBody().put("join_code", code), requestId), sensorNetwork = true,
    )

    private fun sensorBody() = JSONObject().put("csr_pem", csr()).put("capture_notice_acknowledged", true)

    fun connect(room: JoinedRoom): Connection = ConnectionFactory().apply {
        host = room.address.host
        port = if (room.address.port == -1) 5671 else room.address.port
        virtualHost = room.vhost
        saslConfig = DefaultSaslConfig.EXTERNAL
        connectionTimeout = 10_000
        handshakeTimeout = 10_000
        isAutomaticRecoveryEnabled = false
        useSslProtocol(tls(ca, room.certificates))
        enableHostnameVerification()
    }.newConnection()

    private fun room(response: JSONObject, sensorNetwork: Boolean = false): JoinedRoom = JoinedRoom(
        roomId = response.getString("room_id"),
        deviceId = response.getString("device_id"),
        role = response.getString("role"),
        joinKey = response.optString("join_key").takeIf { it.isNotEmpty() },
        historyKey = response.optString("history_key").takeIf { it.isNotEmpty() },
        address = endpoint(response.getString("amqps_uri"), "amqps"),
        vhost = response.getString("vhost"),
        certificates = responseChain(response),
        sensorNetwork = sensorNetwork,
    )

    private fun body(profile: Profile) = JSONObject()
        .put("given_name", profile.givenName)
        .put("family_name", profile.familyName)
        .put("csr_pem", csr())

    private fun post(
        path: String,
        body: JSONObject,
        id: String? = null,
        chain: Array<X509Certificate>? = null,
    ): JSONObject {
        val connection = server.resolve(path).toURL().openConnection() as HttpsURLConnection
        try {
            connection.sslSocketFactory = tls(ca, chain).socketFactory
            connection.instanceFollowRedirects = false
            connection.requestMethod = "POST"
            connection.connectTimeout = 10_000
            connection.readTimeout = 35_000
            connection.doOutput = true
            connection.setRequestProperty("Content-Type", "application/json")
            if (id != null) connection.setRequestProperty("Idempotency-Key", id)
            connection.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            if (connection.responseCode != 201) {
                val code = connection.errorStream?.bufferedReader()?.use {
                    runCatching { JSONObject(it.readText()).getString("code") }.getOrNull()
                }
                throw IngressError(code ?: "REQUEST_FAILED")
            }
            return connection.inputStream.bufferedReader().use { JSONObject(it.readText()) }
        } finally {
            connection.disconnect()
        }
    }

    private fun responseChain(response: JSONObject): Array<X509Certificate> {
        val leaf = certificate(response.getString("client_certificate_pem").toByteArray())
        val intermediates = response.getJSONArray("certificate_chain_pem")
        return Array(intermediates.length() + 1) { index ->
            if (index == 0) leaf else certificate(intermediates.getString(index - 1).toByteArray())
        }
    }

    private fun csr(): String {
        val entry = DeviceIdentity.loadOrCreate()
        val signer = JcaContentSignerBuilder("SHA256withECDSA").build(entry.privateKey)
        val der = JcaPKCS10CertificationRequestBuilder(X500Name("CN=Tower Device"), entry.certificate.publicKey)
            .build(signer).encoded
        val body = Base64.encodeToString(der, Base64.NO_WRAP).chunked(64).joinToString("\n")
        return "-----BEGIN CERTIFICATE REQUEST-----\n$body\n-----END CERTIFICATE REQUEST-----\n"
    }

    companion object {
        fun certificate(bytes: ByteArray): X509Certificate = ByteArrayInputStream(bytes).use {
            CertificateFactory.getInstance("X.509").generateCertificate(it) as X509Certificate
        }

        private fun endpoint(value: String, scheme: String): URI {
            val uri = URI(value.trim())
            require(uri.scheme == scheme && uri.host != null && uri.userInfo == null &&
                uri.query == null && uri.fragment == null && uri.path in listOf("", "/"))
            return uri
        }

        private fun tls(ca: X509Certificate, chain: Array<X509Certificate>?): SSLContext {
            val store = KeyStore.getInstance(KeyStore.getDefaultType()).apply {
                load(null)
                setCertificateEntry("tower-root", ca)
            }
            val trust = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm()).apply {
                init(store)
            }
            val keys = chain?.let {
                val entry = DeviceIdentity.loadOrCreate()
                require(it.first().publicKey.encoded.contentEquals(entry.certificate.publicKey.encoded))
                arrayOf(DeviceKeyManager(entry.privateKey, it))
            }
            return SSLContext.getInstance("TLS").apply { init(keys, trust.trustManagers, null) }
        }
    }
}

private class DeviceKeyManager(
    private val key: PrivateKey,
    private val certificates: Array<X509Certificate>,
) : X509ExtendedKeyManager() {
    override fun getClientAliases(keyType: String?, issuers: Array<out Principal>?): Array<String>? =
        if (supports(keyType)) arrayOf(ALIAS) else null

    override fun chooseClientAlias(keyTypes: Array<out String>?, issuers: Array<out Principal>?, socket: Socket?): String? =
        if (keyTypes?.any(::supports) == true) ALIAS else null

    override fun chooseEngineClientAlias(
        keyTypes: Array<out String>?, issuers: Array<out Principal>?, engine: SSLEngine?,
    ): String? = chooseClientAlias(keyTypes, issuers, null)

    override fun getCertificateChain(alias: String?): Array<X509Certificate>? =
        if (alias == ALIAS) certificates.copyOf() else null

    override fun getPrivateKey(alias: String?): PrivateKey? = if (alias == ALIAS) key else null
    override fun getServerAliases(keyType: String?, issuers: Array<out Principal>?): Array<String>? = null
    override fun chooseServerAlias(keyType: String?, issuers: Array<out Principal>?, socket: Socket?): String? = null

    private fun supports(keyType: String?) = keyType == "EC" || keyType?.startsWith("EC_") == true

    companion object {
        private const val ALIAS = "tower-client"
    }
}
