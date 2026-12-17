// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Test

/** A saved playlist renamed, or moved to another place in the list (1 is the top, under Liked songs). */
class EditPlaylistTest {
    private val a = SavedPlaylist("https://music.youtube.com/playlist?list=PLa", "Morning")
    private val b = SavedPlaylist("https://music.youtube.com/playlist?list=PLb", "Quiet")
    private val c = SavedPlaylist("https://music.youtube.com/playlist?list=PLc", "Road trip")

    private class Kept(var playlists: List<SavedPlaylist>) : PlaylistStore, LikedStore {
        override fun load() = playlists

        override fun save(playlists: List<SavedPlaylist>) {
            this.playlists = playlists
        }

        override fun loadLiked() = emptyList<Song>()

        override fun saveLiked(songs: List<Song>) {}
    }

    private val kept = Kept(listOf(a, b, c))
    private val model = PlaylistsModel(kept, CoroutineScope(Dispatchers.Unconfined), kept)

    @Test fun `renamed in its place, and kept`() {
        model.edit(b, "  Evening  ", 2)
        assertEquals(listOf(a, b.copy(name = "Evening"), c), model.saved)
        assertEquals(model.saved, kept.playlists)
    }

    @Test fun `a blank name keeps the old one`() {
        model.edit(b, "   ", 2)
        assertEquals(listOf(a, b, c), model.saved)
    }

    @Test fun `moved up, down, and renamed at once`() {
        model.edit(c, "Road trip", 1)
        assertEquals(listOf(c, a, b), model.saved)
        model.edit(c, "Drive", 3)
        assertEquals(listOf(a, b, c.copy(name = "Drive")), model.saved)
    }

    @Test fun `a place past either end is the nearest end`() {
        model.edit(a, "Morning", 99)
        assertEquals(listOf(b, c, a), model.saved)
        model.edit(a, "Morning", 0)
        assertEquals(listOf(a, b, c), model.saved)
    }

    @Test fun `a playlist no longer saved is left alone`() {
        model.edit(SavedPlaylist("https://music.youtube.com/playlist?list=PLz", "Gone"), "New", 1)
        assertEquals(listOf(a, b, c), model.saved)
    }
}
