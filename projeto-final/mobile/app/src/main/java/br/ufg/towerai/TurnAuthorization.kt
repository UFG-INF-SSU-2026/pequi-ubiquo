package br.ufg.towerai

internal data class TurnToken(val id: String, val version: Long)

internal class TurnAuthorization(private val session: String, private val clock: () -> Long) {
    private val requests = LinkedHashMap<String, Long>()
    private var highestVersion = -1L
    private var expiresAt = 0L
    var current: TurnToken? = null
        private set

    fun sent(nonce: String) {
        val now = clock()
        requests.entries.removeAll { now - it.value >= 6_000 }
        requests[nonce] = now
    }

    fun authorize(token: TurnToken, responseSession: String, nonce: String, duration: Long, renew: Boolean): Long? {
        if (renew && current != token) return null
        if (!renew && (token.version <= highestVersion || current != null)) return null
        val deadline = deadline(responseSession, nonce, duration) ?: return null
        if (renew && deadline <= expiresAt) return null
        highestVersion = maxOf(highestVersion, token.version)
        expiresAt = deadline
        current = token
        return deadline
    }

    fun deadline(responseSession: String, nonce: String, duration: Long): Long? {
        if (session != responseSession || duration !in 1..6_000) return null
        return ((requests[nonce] ?: return null) + duration).takeIf { it > clock() }
    }

    fun revoke(token: TurnToken): Boolean {
        highestVersion = maxOf(highestVersion, token.version)
        if (current?.let { it.version <= token.version } == true) clear()
        return current == null
    }

    fun clear() {
        current = null
        expiresAt = 0L
    }
}
