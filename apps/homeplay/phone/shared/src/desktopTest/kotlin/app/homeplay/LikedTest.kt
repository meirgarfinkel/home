// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The Liked songs: a list of songs kept on the phone, newest first, played as a playlist. */
class LikedTest {
    private val first = Song("https://music.youtube.com/watch?v=aaaaaaaaaaa", "First\tsong", "Ann Lee", "Mornings", cover = "https://i.ytimg.com/vi/a/hq.jpg")
    private val second = Song("https://music.youtube.com/watch?v=bbbbbbbbbbb", "Second", "Sam Porter")

    private class Kept : PlaylistStore, LikedStore {
        var playlists = emptyList<SavedPlaylist>()
        var liked = emptyList<Song>()

        override fun load() = playlists

        override fun save(playlists: List<SavedPlaylist>) {
            this.playlists = playlists
        }

        override fun loadLiked() = liked

        override fun saveLiked(songs: List<Song>) {
            liked = songs
        }
    }

    private val kept = Kept()
    private val model = PlaylistsModel(kept, CoroutineScope(Dispatchers.Unconfined), kept)

    @Test fun `songs are kept with what is needed to play and show them, tabs in names made spaces`() {
        val text = textOfLiked(listOf(first, second))
        assertEquals(listOf(first.copy(title = "First song"), second), likedOf(text))
    }

    @Test fun `a song is liked once, newest first, and liked again it isn't any more`() {
        model.like(first)
        model.like(second)
        assertEquals(listOf(second, first), model.liked)
        assertTrue(model.isLiked(first))
        model.like(first)
        assertEquals(listOf(second), model.liked)
        assertFalse(model.isLiked(first))
        assertEquals(listOf(second), kept.liked)
    }

    @Test fun `the liked songs open and play as a playlist`() {
        model.like(first)
        model.like(second)
        model.loadAndPlay(LIKED_PLAYLIST)
        assertEquals(listOf(second, first), model.open?.songs)
        assertEquals(listOf(second, first), model.toPlay?.songs)
    }

    @Test fun `no liked songs is an empty list, said so`() {
        model.loadAndPlay(LIKED_PLAYLIST)
        assertEquals("No liked songs yet", model.open?.error)
    }

    @Test fun `what plays is saved to the playlists by its name, and the icon again takes it off`() {
        val link = "https://music.youtube.com/playlist?list=RDAMVMvmS8X64bkZM"
        model.toggleSave(link, "First radio")
        assertEquals(listOf(SavedPlaylist(link, "First radio")), kept.playlists)
        assertTrue(model.isSaved(link))
        model.toggleSave(link, "First radio")
        assertEquals(emptyList<SavedPlaylist>(), kept.playlists)
    }

    @Test fun `only web playlists are saved`() {
        model.toggleSave(PHONE, "Phone")
        model.toggleSave(LIKED, "Liked songs")
        assertEquals(emptyList<SavedPlaylist>(), kept.playlists)
    }

    @Test fun `only web songs can be liked`() {
        assertTrue(likeable(first))
        assertFalse(likeable(Song("content://media/external/audio/media/1", "Mine", "Ann Lee")))
    }
}
