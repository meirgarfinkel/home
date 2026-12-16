// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import java.text.Normalizer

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

enum class SongOrder(val label: String) { TITLE("Title"), ARTIST("Artist"), ALBUM("Album") }

private val MARKS = Regex("\\p{Mn}+")

/** For comparing: no capitals and no accents. */
private fun plain(text: String) = MARKS.replace(Normalizer.normalize(text, Normalizer.Form.NFD), "").lowercase()

/** The [songs] with every word of [search] in their title, artist or album, sorted; those without an artist or album last. */
fun arranged(songs: List<Song>, search: String, order: SongOrder): List<Song> {
    val words = plain(search).split(' ').filter { it.isNotEmpty() }
    val found =
        if (words.isEmpty()) {
            songs
        } else {
            songs.filter { song ->
                val about = plain("${song.title} ${song.artist} ${song.album}")
                words.all { it in about }
            }
        }

    class Keyed(val song: Song) {
        val title = plain(song.title)
        val group = plain(if (order == SongOrder.ARTIST) song.artist else song.album)
    }
    val byTitle = compareBy<Keyed> { it.title }
    val sorting =
        when (order) {
            SongOrder.TITLE -> byTitle
            SongOrder.ARTIST -> compareBy<Keyed>({ it.group.isEmpty() }, { it.group }).then(byTitle)
            SongOrder.ALBUM -> compareBy<Keyed>({ it.group.isEmpty() }, { it.group }, { it.song.track }).then(byTitle)
        }
    return found.map(::Keyed).sortedWith(sorting).map { it.song }
}
