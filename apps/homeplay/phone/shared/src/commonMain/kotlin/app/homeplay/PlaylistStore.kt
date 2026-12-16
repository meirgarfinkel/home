// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

data class SavedPlaylist(val link: String, val name: String)

/** Where the saved playlists are kept: one per line, link, tab, name ([savedOf], [textOf]). */
interface PlaylistStore {
    fun load(): List<SavedPlaylist>

    fun save(playlists: List<SavedPlaylist>)
}

fun savedOf(text: String): List<SavedPlaylist> =
    text.lines().mapNotNull { line ->
        val parts = line.split('\t', limit = 2)
        if (parts.size == 2) SavedPlaylist(parts[0], parts[1]) else null
    }

fun textOf(playlists: List<SavedPlaylist>) = playlists.joinToString("") { "${it.link}\t${it.name.replace(Regex("\\s+"), " ")}\n" }
