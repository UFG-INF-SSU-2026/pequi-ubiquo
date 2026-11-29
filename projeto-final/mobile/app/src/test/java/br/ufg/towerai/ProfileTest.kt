package br.ufg.towerai

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ProfileTest {
    @Test
    fun preservesCompoundGivenNameAndAllFamilyNames() {
        val profile = Profile.fromInput("  Maria  Eduarda ", " Oliveira Costa ")!!
        assertEquals("Maria Eduarda", profile.givenName)
        assertEquals("Oliveira Costa", profile.familyName)
        assertEquals("Maria Eduarda Oliveira Costa", profile.fullName)
    }

    @Test
    fun rejectsMissingOrInvalidFields() {
        assertNull(Profile.fromInput("", "Costa"))
        assertNull(Profile.fromInput("Maria", " \t \u00a0"))
        assertNull(Profile.fromInput("Maria\u0000", "Costa"))
        assertNull(Profile.fromInput("Maria", "a".repeat(201)))
    }
}
