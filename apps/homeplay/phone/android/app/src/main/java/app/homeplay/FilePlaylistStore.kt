// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import java.io.File

/** The saved playlists in a file in the app's own storage, the liked songs in another beside it. */
class FilePlaylistStore(private val file: File) : PlaylistStore, LikedStore {
    private val likedFile = File(file.parentFile, "liked.tsv")

    override fun load(): List<SavedPlaylist> = if (file.exists()) savedOf(file.readText()) else emptyList()

    override fun save(playlists: List<SavedPlaylist>) = write(file, textOf(playlists))

    override fun loadLiked(): List<Song> = if (likedFile.exists()) likedOf(likedFile.readText()) else emptyList()

    override fun saveLiked(songs: List<Song>) = write(likedFile, textOfLiked(songs))

    /** Written beside the old file, then swapped in, so a crash can't leave half a list. */
    private fun write(to: File, text: String) {
        val fresh = File(to.path + ".new")
        fresh.writeText(text)
        check(fresh.renameTo(to)) { "Couldn't save the list" }
    }
}
