// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

/** The liked songs' queue address and their place among the playlists (never removed, only emptied). */
const val LIKED = "liked"

val LIKED_PLAYLIST = SavedPlaylist(LIKED, "Liked songs")

/** Where the liked songs are kept: one per line, address, title, artist, album and cover, between tabs. */
interface LikedStore {
    fun loadLiked(): List<Song>

    fun saveLiked(songs: List<Song>)
}

/** Only songs from the web: the phone's own have no address another phone, or a reinstall, could play. */
fun likeable(song: Song) = WebSources.of(song.address) != null

fun likedOf(text: String): List<Song> =
    text.lines().mapNotNull { line ->
        val parts = line.split('\t')
        if (parts.size < 5 || parts[0].isBlank()) null else Song(parts[0], parts[1], parts[2], parts[3], cover = parts[4].ifEmpty { null })
    }

fun textOfLiked(songs: List<Song>) =
    songs.joinToString("") { song ->
        listOf(song.address, song.title, song.artist, song.album, song.cover.orEmpty()).joinToString("\t") { it.replace(Regex("\\s+"), " ") } + "\n"
    }
