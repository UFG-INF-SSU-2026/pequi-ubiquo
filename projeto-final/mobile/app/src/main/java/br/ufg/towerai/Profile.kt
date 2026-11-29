package br.ufg.towerai

import java.text.Normalizer

class Profile private constructor(val givenName: String, val familyName: String) {
    val fullName: String get() = "$givenName $familyName"

    companion object {
        private val whitespace = Regex("[\\p{Z}\\s]+")

        fun fromInput(givenName: String, familyName: String): Profile? {
            val given = clean(givenName) ?: return null
            val family = clean(familyName) ?: return null
            return Profile(given, family)
        }

        private fun clean(value: String): String? {
            val canonical = Normalizer.normalize(value.replace(whitespace, " ").trim(), Normalizer.Form.NFC)
            return canonical.takeIf {
                it.isNotEmpty() && it.codePointCount(0, it.length) <= 200 && it.none(Char::isISOControl)
            }
        }
    }
}
