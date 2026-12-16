// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import java.io.File

/** The saved playlists in a file in the app's own storage. */
class FilePlaylistStore(private val file: File) : PlaylistStore {
    override fun load(): List<SavedPlaylist> = if (file.exists()) savedOf(file.readText()) else emptyList()

    override fun save(playlists: List<SavedPlaylist>) {
        // Written beside the old file, then swapped in, so a crash can't leave half a list
        val fresh = File(file.path + ".new")
        fresh.writeText(textOf(playlists))
        check(fresh.renameTo(file)) { "Couldn't save the list" }
    }
}
