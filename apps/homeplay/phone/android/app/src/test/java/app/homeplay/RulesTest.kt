// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import app.homeplay.FailureRule.Action.RETRY
import app.homeplay.FailureRule.Action.SKIP
import app.homeplay.FailureRule.Action.STOP
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

class RulesTest {
    @get:Rule val folder = TemporaryFolder()

    @Test fun `playlist links are recognized in every usual form`() {
        val standard = "https://music.youtube.com/playlist?list=PLabc_-123"
        listOf(
            standard,
            " https://music.youtube.com/playlist?list=PLabc_-123&si=XYZ ",
            "https://www.youtube.com/playlist?list=PLabc_-123",
            "https://music.youtube.com/watch?v=vmS8X64bkZM&list=PLabc_-123",
            "My mix https://youtube.com/playlist?si=XYZ&list=PLabc_-123",
        ).forEach { assertEquals(it, standard, WebSources.playlistLink(it)) }
    }

    @Test fun `anything else is refused`() {
        listOf(
            "",
            "PLabc",
            "https://music.youtube.com/watch?v=vmS8X64bkZM",
            "https://example.com/playlist?list=PLabc",
            "https://music.youtube.com/playlist?list=RDMMabcdefghijk",
        ).forEach { assertNull(it, WebSources.playlistLink(it)) }
        val radio = "https://music.youtube.com/playlist?list=RDCLAK5uy_x"
        assertEquals(radio, WebSources.playlistLink(radio))
    }

    @Test fun `mixes are saved in the standard form`() {
        assertEquals(
            "https://music.youtube.com/playlist?list=RDAMVMvmS8X64bkZM",
            WebSources.playlistLink("https://music.youtube.com/watch?v=vmS8X64bkZM&list=RDAMVMvmS8X64bkZM"),
        )
        assertEquals(
            "https://music.youtube.com/playlist?list=RDvmS8X64bkZM",
            WebSources.playlistLink("https://www.youtube.com/watch?v=vmS8X64bkZM&list=RDvmS8X64bkZM"),
        )
    }

    @Test fun `a song's radio is its Mix`() {
        val radio = "https://music.youtube.com/playlist?list=RDAMVMvmS8X64bkZM"
        assertEquals(radio, WebSources.radioLink("https://www.youtube.com/watch?v=vmS8X64bkZM"))
        assertEquals(radio, WebSources.radioLink("https://music.youtube.com/watch?v=vmS8X64bkZM&si=x"))
        assertEquals(radio, WebSources.radioLink("https://youtu.be/vmS8X64bkZM"))
        assertNull(WebSources.radioLink("content://media/external/audio/media/1"))
    }

    @Test fun `only Mixes are endless`() {
        assertTrue(WebSources.endless("https://music.youtube.com/playlist?list=RDAMVMvmS8X64bkZM"))
        assertTrue(WebSources.endless("https://music.youtube.com/playlist?list=RDvmS8X64bkZM"))
        listOf("https://music.youtube.com/playlist?list=PLabc_-123", "https://music.youtube.com/playlist?list=RDCLAK5uy_x", PHONE, null)
            .forEach { assertFalse(it, WebSources.endless(it)) }
    }

    @Test fun `a song's address says which platform it comes from`() {
        assertEquals(YouTube, WebSources.of("https://www.youtube.com/watch?v=vmS8X64bkZM"))
        assertEquals(YouTube, WebSources.of("https://music.youtube.com/playlist?list=PLabc"))
        assertNull(WebSources.of("content://media/external/audio/media/12"))
        assertNull(WebSources.of("https://example.com/youtube.com/"))
    }

    @Test fun `a large cover is asked for where the platform may have one`() {
        val listed = "https://i.ytimg.com/vi/vmS8X64bkZM/hqdefault.jpg?sqp=abc&rs=xyz"
        assertEquals("https://i.ytimg.com/vi/vmS8X64bkZM/maxresdefault.jpg", WebSources.largeCover(listed))
        assertNull(WebSources.largeCover("content://media/external/audio/media/12/albumart"))
    }

    @Test fun `the list survives a restart, with odd names`() {
        val file = File(folder.root, "playlists.tsv")
        assertEquals(emptyList<SavedPlaylist>(), PlaylistStore(file).load())
        PlaylistStore(file).save(listOf(SavedPlaylist("a", "שירי שבת"), SavedPlaylist("b", "Tab\there\nand line")))
        assertEquals(listOf(SavedPlaylist("a", "שירי שבת"), SavedPlaylist("b", "Tab here and line")), PlaylistStore(file).load())
        PlaylistStore(file).save(emptyList())
        assertEquals(emptyList<SavedPlaylist>(), PlaylistStore(file).load())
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

    @Test fun `times are written as on a clock`() {
        assertEquals(listOf("0:00", "0:09", "3:05", "1:02:03"), listOf(0L, 9_999L, 185_000L, 3_723_000L).map(::clock))
    }

    @Test fun `the full player offers a radio for a web song, and Save while a Mix plays`() {
        val mix = "https://music.youtube.com/playlist?list=RDAMVMvmS8X64bkZM"
        val web = Song("https://www.youtube.com/watch?v=vmS8X64bkZM", "First", "Ann Lee")
        fun now(queue: String, song: Song = web) = Now(queue, "Quiet", 0, song, true, false, false, 0)
        val ordinary = now("https://music.youtube.com/playlist?list=PLabc_-123")
        assertEquals(RadioState.RADIO, radioState(ordinary, emptyList(), starting = false, saving = false))
        assertEquals(RadioState.STARTING, radioState(ordinary, emptyList(), starting = true, saving = false))
        assertEquals(RadioState.SAVE, radioState(now(mix), emptyList(), starting = false, saving = false))
        assertEquals(RadioState.SAVING, radioState(now(mix), emptyList(), starting = false, saving = true))
        assertEquals(RadioState.SAVED, radioState(now(mix), listOf(SavedPlaylist(mix, "Mix")), starting = false, saving = false))
        assertNull(radioState(now(PHONE, Song("content://media/external/audio/media/1", "Rain", "")), emptyList(), false, false))
    }
}
