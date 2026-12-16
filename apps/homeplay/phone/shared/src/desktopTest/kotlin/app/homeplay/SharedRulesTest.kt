// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import app.homeplay.FailureRule.Action.RETRY
import app.homeplay.FailureRule.Action.SKIP
import app.homeplay.FailureRule.Action.STOP
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The rules both phones share: what a radio adds, where it wanders from, and what a failed song does. */
class SharedRulesTest {
    private val songs = List(4) { Song("$it", "Song $it", "Ann Lee") }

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

    @Test fun `wants more with five songs or fewer left`() {
        assertTrue(wantsMore(5))
        assertFalse(wantsMore(6))
        assertTrue(wantsMore(0))
    }

    @Test fun `a failed song is retried once, then skipped`() {
        val rule = FailureRule()
        assertEquals(listOf(RETRY, SKIP, RETRY), listOf(rule.failed("a", true), rule.failed("a", true), rule.failed("b", true)))
    }

    @Test fun `five failed songs in a row stop it, but a song that plays starts the count again`() {
        val rule = FailureRule()
        fun lose(song: String) = rule.failed(song, true).let { rule.failed(song, true) }
        assertEquals(listOf(SKIP, SKIP, SKIP, SKIP, STOP), listOf("a", "b", "c", "d", "e").map(::lose))
        assertEquals(listOf(SKIP, SKIP), listOf("f", "g").map(::lose))
        rule.playing()
        assertEquals(listOf(SKIP, SKIP, SKIP, SKIP, STOP), listOf("h", "i", "j", "k", "l").map(::lose))
    }

    @Test fun `a failed last song stops it`() {
        val rule = FailureRule()
        assertEquals(listOf(RETRY, STOP), listOf(rule.failed("a", false), rule.failed("a", false)))
    }

    @Test fun `a song's own length wins over what its audio file says`() {
        assertEquals(Progress(60_000, 220_000), heard(60_000, 440_000, 220_000))
        assertEquals(Progress(60_000, 440_000), heard(60_000, 440_000, null))
        assertEquals(Progress(220_000, 220_000), heard(225_000, 440_000, 220_000))
    }

    @Test fun `a song with a known length ends a second after it`() {
        assertFalse(pastEnd(220_500, 220_000))
        assertTrue(pastEnd(221_000, 220_000))
        assertFalse(pastEnd(500_000, null))
    }

    @Test fun `the player's failure says the web's answer and the player's words`() {
        assertEquals("HTTP 403: Forbidden: The operation couldn't be completed", playerProblem("The operation couldn't be completed", 403, "Forbidden"))
        assertEquals("Cannot Open", playerProblem("Cannot Open", 0, null))
        assertEquals("error -12938: Cannot Open", playerProblem("Cannot Open", -12938, null))
        assertEquals("the player gave no reason", playerProblem(null, null, " "))
    }
}
