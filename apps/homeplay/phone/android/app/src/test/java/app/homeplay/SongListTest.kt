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
}
