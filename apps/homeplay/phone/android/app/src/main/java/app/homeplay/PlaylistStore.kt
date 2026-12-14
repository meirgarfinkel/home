// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import java.io.File

data class SavedPlaylist(val link: String, val name: String)

/** The saved playlists, one per line: link, tab, name. */
class PlaylistStore(private val file: File) {
    fun load(): List<SavedPlaylist> {
        if (!file.exists()) return emptyList()
        return file.readLines().mapNotNull { line ->
            val parts = line.split('\t', limit = 2)
            if (parts.size == 2) SavedPlaylist(parts[0], parts[1]) else null
        }
    }

    fun save(playlists: List<SavedPlaylist>) {
        // Written beside the old file, then swapped in, so a crash can't leave half a list
        val fresh = File(file.path + ".new")
        fresh.writeText(playlists.joinToString("") { "${it.link}\t${it.name.replace(Regex("\\s+"), " ")}\n" })
        check(fresh.renameTo(file)) { "Couldn't save the list" }
    }
}
