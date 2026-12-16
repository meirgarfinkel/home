// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

/**
 * One song. Its [address] is its page on a platform, or its `content:` address on the phone. Only a phone song has a
 * [folder]: the storage it is on and the path there, like `external_primary:Music/Rock/`.
 */
data class Song(
    val address: String,
    val title: String,
    val artist: String,
    val album: String = "",
    val track: Int = 0,
    val cover: String? = null,
    val folder: String = "",
)

data class Playlist(val name: String, val songs: List<Song>)

/** Those of [read] that aren't in [have], each once, in their order. */
fun newSongs(have: List<Song>, read: List<Song>): List<Song> {
    val seen = have.mapTo(HashSet()) { it.address }
    return read.filter { seen.add(it.address) }
}

private fun artistKey(song: Song) = song.artist.trim().lowercase()

/**
 * Those of [read] that keep any [window] songs in a row to at most [most] by one artist; songs with no artist are never
 * held back.
 */
fun spread(have: List<Song>, read: List<Song>, most: Int = 3, window: Int = 6): List<Song> {
    val recent = ArrayDeque(have.takeLast(window - 1).map(::artistKey))
    val kept = mutableListOf<Song>()
    for (song in read) {
        val artist = artistKey(song)
        if (artist.isNotEmpty() && recent.count { it == artist } >= most) continue
        kept += song
        recent.addLast(artist)
        if (recent.size > window - 1) recent.removeFirst()
    }
    return kept
}

/** What a reading adds after [have]: its new songs, spread; if spreading leaves none, the first new one, never to stall. */
fun nextSongs(have: List<Song>, read: List<Song>): List<Song> {
    val fresh = newSongs(have, read)
    return spread(have, fresh).ifEmpty { fresh.take(1) }
}

/**
 * The song more is read after, so that a radio drifts: by an artist other than the first song's, the latest [heard] to
 * its end, else the latest in the queue; never one [skipped] (addresses) before its end. Failing those, the latest not
 * skipped.
 */
fun wanderFrom(queue: List<Song>, heard: List<Song> = emptyList(), skipped: Set<String> = emptySet()): Song {
    val first = artistKey(queue.first())
    fun fits(song: Song) = song.address !in skipped && artistKey(song) != first
    return heard.lastOrNull(::fits) ?: queue.lastOrNull(::fits) ?: queue.lastOrNull { it.address !in skipped } ?: queue.last()
}

/** Whether a queue that never ends should read more, with [left] songs to come. */
fun wantsMore(left: Int) = left <= 5

/** How the Songs page orders the phone's songs. */
enum class SongOrder(val label: String) { TITLE("Title"), ARTIST("Artist"), ALBUM("Album") }

/**
 * A folder with music in it, or in folders [inside] it. [path] is as in [Song.folder], [where] the folders it is in, for
 * telling two of the same name apart, and [songs] how many there are, with those inside.
 */
data class MusicFolder(val path: String, val name: String, val where: String, val songs: Int, val inside: List<MusicFolder>)
