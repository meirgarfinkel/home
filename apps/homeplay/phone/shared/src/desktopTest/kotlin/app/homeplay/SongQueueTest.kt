// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** The iPhone's queue: what plays next, shuffled or not, repeated or not, and which songs were heard or skipped. */
class SongQueueTest {
    private val songs = List(6) { Song("s$it", "Song $it", "Artist $it") }
    private val q = SongQueue().also { it.play("list", "Mix", songs, 2) }

    private fun titles(next: List<Pair<Int, Song>>) = next.map { it.second.address }

    @Test fun `plays from the song chosen, then on in order`() {
        assertEquals("s2", q.current()?.address)
        assertEquals(listOf("s3", "s4", "s5"), titles(q.upNext()))
        assertTrue(q.advance(auto = true))
        assertEquals("s3", q.current()?.address)
    }

    @Test fun `the end stops it, unless the queue repeats`() {
        q.jump(5)
        assertFalse(q.advance(auto = true))
        q.repeat = Repeat.ALL
        assertEquals(listOf("s0", "s1", "s2", "s3", "s4"), titles(q.upNext()))
        assertTrue(q.advance(auto = true))
        assertEquals("s0", q.current()?.address)
    }

    @Test fun `one song repeated plays again on its own, but Next goes on`() {
        q.repeat = Repeat.ONE
        assertTrue(q.advance(auto = true))
        assertEquals("s2", q.current()?.address)
        assertTrue(q.advance(auto = false))
        assertEquals("s3", q.current()?.address)
    }

    @Test fun `shuffle keeps the song playing and plays every other one once`() {
        q.shuffle(true)
        assertEquals("s2", q.current()?.address)
        assertEquals(setOf("s0", "s1", "s3", "s4", "s5"), titles(q.upNext()).toSet())
        assertEquals(5, q.left())
        q.shuffle(false)
        assertEquals(listOf("s3", "s4", "s5"), titles(q.upNext()))
    }

    @Test fun `previous goes back a song, and stays on the first`() {
        q.previous()
        assertEquals("s1", q.current()?.address)
        q.jump(0)
        q.previous()
        assertEquals("s0", q.current()?.address)
    }

    @Test fun `songs played to their end are heard, songs left early are skipped`() {
        q.advance(auto = true)
        q.advance(auto = false)
        q.jump(0)
        assertEquals(listOf("s2"), q.heard.map { it.address })
        assertEquals(setOf("s3", "s4"), q.skipped)
    }

    @Test fun `a new queue forgets what was heard and skipped`() {
        q.advance(auto = true)
        q.advance(auto = false)
        q.play("other", "Other", songs, 0)
        assertTrue(q.heard.isEmpty() && q.skipped.isEmpty())
    }

    @Test fun `a radio keeps the song playing and replaces the rest`() {
        val radio = List(3) { Song("r$it", "Radio $it", "Sam Porter") }
        q.startRadio(Radio("radio-link", "Song 2 radio", radio))
        assertEquals("radio-link", q.link)
        assertEquals("Song 2 radio", q.name)
        assertEquals(listOf("s2", "r0", "r1", "r2"), q.songs.map { it.address })
        assertEquals("s2", q.current()?.address)
        assertEquals(0, q.index)
    }

    @Test fun `added songs come after the rest`() {
        q.add(listOf(Song("n", "New", "Ann Lee")))
        assertEquals(listOf("s3", "s4", "s5", "n"), titles(q.upNext()))
        q.shuffle(true)
        q.add(listOf(Song("m", "More", "Ann Lee")))
        assertEquals("m", titles(q.upNext()).last())
    }

    @Test fun `an empty queue has nothing`() {
        val empty = SongQueue()
        assertNull(empty.current())
        assertEquals(emptyList<Pair<Int, Song>>(), empty.upNext())
        assertFalse(empty.advance(auto = true))
    }
}
