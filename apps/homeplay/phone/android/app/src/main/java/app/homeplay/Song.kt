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
