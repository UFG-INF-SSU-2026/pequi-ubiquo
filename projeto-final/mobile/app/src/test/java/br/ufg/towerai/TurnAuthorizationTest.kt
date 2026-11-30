package br.ufg.towerai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class TurnAuthorizationTest {
    @Test
    fun grantAndRenewalUseOwnMonotonicRequestAndRejectReplays() {
        var now = 100L
        val guard = TurnAuthorization("session", { now })
        val token = TurnToken("first", 1)
        guard.sent("first-nonce")
        now += 500
        assertNull(guard.authorize(token, "old-session", "first-nonce", 6000, false))
        assertEquals(6100L, guard.authorize(token, "session", "first-nonce", 6000, false))
        guard.sent("renewal")
        assertEquals(6600L, guard.authorize(token, "session", "renewal", 6000, true))
        assertNull(guard.authorize(token, "session", "renewal", 6000, true))
        assertTrue(guard.revoke(token))
        guard.sent("stale")
        assertNull(guard.authorize(token, "session", "stale", 6000, false))
        val second = TurnToken("second", 2)
        assertEquals(6600L, guard.authorize(second, "session", "renewal", 6000, false))
        assertTrue(guard.revoke(second))
        now += 6500
        assertNull(guard.authorize(TurnToken("third", 3), "session", "stale", 6000, false))
    }
}
