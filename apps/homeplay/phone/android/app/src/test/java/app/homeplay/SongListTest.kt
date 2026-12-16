// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import org.junit.Assert.assertEquals
import org.junit.Test

/** Searching and sorting the phone's songs. */
class SongListTest {
    private val songs =
        listOf(
            Song("1", "Río", "Sam Porter", "Water", track = 2),
            Song("2", "autumn", "Ann Lee", "Seasons", track = 1),
            Song("3", "Rain", "", "Water", track = 1),
            Song("4", "Zebra", "ann lee", "", track = 0),
        )

    private fun titles(search: String = "", order: SongOrder = SongOrder.TITLE) = arranged(songs, search, order).map { it.title }

    @Test fun `by title, whatever the case and accents`() = assertEquals(listOf("autumn", "Rain", "Río", "Zebra"), titles())

    @Test fun `by artist, the unnamed last`() =
        assertEquals(listOf("autumn", "Zebra", "Río", "Rain"), titles(order = SongOrder.ARTIST))

    @Test fun `by album, in the album's own order, the unnamed last`() =
        assertEquals(listOf("autumn", "Rain", "Río", "Zebra"), titles(order = SongOrder.ALBUM))

    @Test fun `every word typed has to be in the title, artist or album`() {
        assertEquals(listOf("Río"), titles("rio"))
        assertEquals(listOf("autumn", "Zebra"), titles(" LEE ann"))
        assertEquals(listOf("Río"), titles("water sam"))
        assertEquals(emptyList<String>(), titles("nothing like it"))
    }

    @Test fun `more songs drop the ones already had`() {
        val (a, b, c, d) = songs
        assertEquals(listOf(c, d), newSongs(listOf(a, b), listOf(b, c, c, d, a)))
        assertEquals(emptyList<Song>(), newSongs(listOf(a, b), listOf(a)))
    }

    private fun by(artist: String, n: Int) = Song("$artist-$n", "$artist $n", artist)

    @Test fun `no artist more than three times in six songs`() {
        val have = listOf(by("A", 1), by("B", 1), by("A", 2))
        val read = listOf(by("A", 3), by("A", 4), by("C", 1), by("A", 5), by("D", 1), by("A", 6))
        assertEquals(listOf("A 3", "C 1", "D 1", "A 6"), spread(have, read).map { it.title })
    }

    @Test fun `artists are compared without case or spaces around`() {
        val have = listOf(by("Ann Lee", 1), by("Ann Lee", 2), by("Ann Lee", 3))
        assertEquals(emptyList<Song>(), spread(have, listOf(Song("x", "x", " ann lee "))))
    }

    @Test fun `songs with no artist are never held back`() {
        val read = listOf(Song("x", "x", ""), Song("y", "y", ""))
        assertEquals(read, spread(listOf(Song("w", "w", "")), read))
    }

    @Test fun `a reading spread to nothing keeps its first new song`() {
        val have = listOf(by("A", 1), by("A", 2), by("A", 3))
        assertEquals(listOf("A 4"), nextSongs(have, listOf(by("A", 1), by("A", 4), by("A", 5))).map { it.title })
        assertEquals(emptyList<Song>(), nextSongs(have, listOf(by("A", 1))))
    }

    @Test fun `the radio wanders from the latest song by another artist`() {
        assertEquals("B 2", wanderFrom(listOf(by("A", 1), by("B", 1), by("C", 1), by("B", 2), by("A", 2))).title)
        assertEquals("A 2", wanderFrom(listOf(by("A", 1), by("A", 2))).title)
    }

    @Test fun `the radio never wanders from a skipped song`() {
        val queue = listOf(by("A", 1), by("B", 1), by("C", 1), by("A", 2))
        assertEquals("B 1", wanderFrom(queue, skipped = setOf("C-1")).title)
        assertEquals("A 2", wanderFrom(queue, skipped = setOf("B-1", "C-1")).title)
    }

    @Test fun `the radio wanders from the latest song heard to its end`() {
        val queue = listOf(by("A", 1), by("B", 1), by("C", 1), by("D", 1), by("E", 1))
        assertEquals("C 1", wanderFrom(queue, heard = listOf(by("B", 1), by("C", 1), by("A", 1))).title)
    }
}
