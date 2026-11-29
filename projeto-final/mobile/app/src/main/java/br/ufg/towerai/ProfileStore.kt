package br.ufg.towerai

import android.content.Context

internal class ProfileStore(context: Context) {
    private val preferences = context.getSharedPreferences(FILE, Context.MODE_PRIVATE)

    fun load(): Profile? = Profile.fromInput(
        preferences.getString("given_name", "").orEmpty(),
        preferences.getString("family_name", "").orEmpty(),
    )

    fun save(profile: Profile): Boolean = preferences.edit()
        .putString("given_name", profile.givenName)
        .putString("family_name", profile.familyName)
        .commit()

    companion object {
        const val FILE = "tower_profile"
    }
}
