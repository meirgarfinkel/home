// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.performImeAction
import androidx.compose.ui.test.TouchInjectionScope
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertIsNotSelected
import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.click
import androidx.compose.ui.test.hasScrollAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.percentOffset
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToIndex
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.performTextReplacement
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipe
import androidx.media3.common.Player
import app.home.paper.PaperTheme
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], qualifiers = "w411dp-h891dp-xhdpi")
class ScreensTest {
    @get:Rule val compose = createComposeRule()

    private val quiet = SavedPlaylist("link-1", "Quiet")
    private val morning = SavedPlaylist("link-2", "Morning")
    private val first = Song("https://www.youtube.com/watch?v=1", "First", "Ann Lee")
    private val songs = listOf(first, Song("2", "Second", "Sam Porter"), Song("3", "Third", ""))
    private val events = mutableListOf<String>()
    private var sought = -1L

    private fun now(song: Song = first, playing: Boolean = true, failed: Boolean = false) =
        Now("link-1", "Quiet", 0, song, playing, failed, shuffle = false, repeat = Repeat.OFF)

    private fun fullPlayer(
        now: Now,
        progress: Progress = Progress(),
        radio: RadioState? = RadioState.RADIO,
        radioMessage: String? = null,
        liked: Boolean? = null,
        saved: Boolean? = null,
    ) =
        compose.setContent {
            PaperTheme {
                FullPlayer(
                    now, progress, next = listOf(1 to songs[1], 2 to songs[2]),
                    onClose = { events += "close" }, onSeek = { events += "seek"; sought = it }, onPrevious = { events += "previous" },
                    onPlayPause = { events += "play" }, onNext = { events += "next" }, onShuffle = { events += "shuffle $it" },
                    onRepeat = { events += "repeat" }, onSong = { events += "song $it" },
                    radio = radio, radioMessage = radioMessage, onRadio = { events += "radio" },
                    saved = saved, onSave = { events += "save" }, liked = liked, onLike = { events += "like" },
                )
            }
        }

    private fun playlistsScreen(found: Found? = null, message: String? = "A message", liked: Int = 0) =
        compose.setContent {
            PaperTheme {
                PlaylistsScreen(
                    saved = listOf(quiet, morning),
                    liked = liked,
                    nowQueue = null,
                    message = message,
                    found = found,
                    onSubmit = { events += "submit $it" },
                    onClearSearch = { events += "clear search" },
                    onFound = { events += "found ${it.title}" },
                    onOpen = { events += "open ${it.name}" },
                    onRemove = { events += "remove ${it.name}" },
                    onEdit = { p, name, place -> events += "edit ${p.name} to $name at $place" },
                )
            }
        }

    private val field = "Search songs, or paste a playlist link"

    @Test fun `an empty search does nothing`() {
        playlistsScreen()
        compose.onNodeWithContentDescription(field).performImeAction()
        assertEquals(emptyList<String>(), events)
    }

    @Test fun `a link is opened from the search, with no button, and playlists are opened, and removed after a confirmation`() {
        playlistsScreen()
        compose.onNodeWithText("A message").assertExists()
        compose.onNodeWithText("Add").assertDoesNotExist()
        compose.onNodeWithText("Search").assertDoesNotExist()
        compose.onNodeWithContentDescription(field).performTextInput("https://music.youtube.com/playlist?list=PLx")
        compose.onNodeWithContentDescription(field).performImeAction()
        compose.onNodeWithText("https://music.youtube.com/playlist?list=PLx").assertDoesNotExist()
        compose.onNodeWithText("Quiet").performClick()
        compose.onNodeWithContentDescription("Remove Quiet").performClick()
        compose.onNodeWithText("Cancel").performClick()
        compose.onNodeWithContentDescription("Remove Quiet").performClick()
        compose.onNodeWithText("Remove").performClick()
        assertEquals(listOf("submit https://music.youtube.com/playlist?list=PLx", "open Quiet", "remove Quiet"), events)
    }

    @Test fun `each saved playlist has its edit button`() {
        playlistsScreen()
        compose.onNodeWithContentDescription("Edit Quiet").assertExists()
        compose.onNodeWithContentDescription("Edit Morning").assertExists()
    }

    private fun editCard(playlist: SavedPlaylist, place: Int, count: Int) =
        compose.setContent {
            PaperTheme { EditPlaylistCard(playlist, place, count, { name, at -> events += "edit to $name at $at" }, { events += "cancel" }) }
        }

    @Test fun `a playlist is renamed and moved up by its arrow`() {
        editCard(morning, 2, 2)
        compose.onNodeWithText("of 2").assertExists()
        compose.onNodeWithContentDescription("Move down").assertIsNotEnabled()
        compose.onNodeWithContentDescription("Name").performTextReplacement("Mornings")
        compose.onNodeWithContentDescription("Move up").performClick()
        compose.onNodeWithContentDescription("Move up").assertIsNotEnabled()
        compose.onNodeWithText("Save").performClick()
        assertEquals(listOf("edit to Mornings at 1"), events)
    }

    @Test fun `a typed place past the end is the end, and Cancel changes nothing`() {
        editCard(quiet, 1, 3)
        compose.onNodeWithContentDescription("Place").performTextReplacement("9")
        compose.onNodeWithContentDescription("Move down").assertIsNotEnabled()
        compose.onNodeWithText("Save").performClick()
        compose.onNodeWithText("Cancel").performClick()
        assertEquals(listOf("edit to Quiet at 3", "cancel"), events)
    }

    @Test fun `the only playlist has no place to change`() {
        editCard(quiet, 1, 1)
        compose.onNodeWithText("Place in the list").assertDoesNotExist()
    }

    @Test fun `words search for songs`() {
        playlistsScreen()
        compose.onNodeWithContentDescription(field).performTextInput("piano")
        compose.onNodeWithContentDescription(field).performImeAction()
        compose.onNodeWithText("piano").assertExists() // the words stay, for the results under them
        assertEquals(listOf("submit piano"), events)
    }

    @Test fun `found songs replace the playlists, and one tapped plays`() {
        playlistsScreen(Found("piano", songs), message = null)
        compose.onNodeWithText("Songs for “piano”").assertExists()
        compose.onNodeWithText("Quiet").assertDoesNotExist()
        compose.onNodeWithText("Second").performClick()
        assertEquals(listOf("found Second"), events)
    }

    @Test fun `clearing the field goes back to the playlists`() {
        playlistsScreen(Found("piano", songs), message = null)
        compose.onNodeWithContentDescription(field).performTextInput("piano")
        compose.onNodeWithContentDescription("Clear").performClick()
        assertEquals(listOf("clear search"), events)
    }

    @Test fun `a search says when nothing is found or YouTube can't be reached`() {
        playlistsScreen(Found("zzz", emptyList()), message = null)
        compose.onNodeWithText("No songs found for “zzz”").assertExists()
    }

    @Test fun `a search that failed says why`() {
        playlistsScreen(Found("x", error = "Can't reach the site."), message = null)
        compose.onNodeWithText("Can't reach the site.").assertExists()
    }

    @Test fun `a search under way says so`() {
        playlistsScreen(Found("x"), message = null)
        compose.onNodeWithText("Searching...").assertExists()
    }

    @Test fun `a playlist opened from a link can be saved from its page`() {
        compose.setContent {
            PaperTheme {
                PlaylistScreen(OpenPlaylist(quiet, songs), null, false, {}, {}, {}, {}, saved = false, onSave = { events += "save" })
            }
        }
        compose.onNodeWithContentDescription("Save to Playlists").assertIsOff().performClick()
        assertEquals(listOf("save"), events)
    }

    @Test fun `the liked songs' page has nothing to save`() {
        compose.setContent { PaperTheme { PlaylistScreen(OpenPlaylist(LIKED_PLAYLIST, songs), null, false, {}, {}, {}, {}) } }
        compose.onNodeWithContentDescription("Save to Playlists").assertDoesNotExist()
    }

    @Test fun `an endless playlist reads more near its end`() {
        val many = List(30) { Song("s$it", "Song $it", "Ann Lee") }
        compose.setContent {
            PaperTheme {
                PlaylistScreen(OpenPlaylist(quiet, many, endless = true), null, false, {}, {}, {}, onMore = { events += "more" })
            }
        }
        assertEquals(emptyList<String>(), events)
        compose.onNode(hasScrollAction()).performScrollToIndex(29)
        compose.waitForIdle()
        assertEquals(listOf("more"), events)
    }

    @Test fun `an endless playlist says when it is reading more, or couldn't`() {
        compose.setContent {
            PaperTheme {
                PlaylistScreen(OpenPlaylist(quiet, songs, endless = true, readingMore = true, moreError = "Can't reach the site."), null, false, {}, {}, {}, {})
            }
        }
        compose.onNodeWithText("Reading more...").assertExists()
        compose.onNodeWithText("Can't reach the site.").assertExists()
    }

    @Test fun `a playlist marks the current song and any song can be picked`() {
        compose.setContent {
            PaperTheme {
                PlaylistScreen(OpenPlaylist(quiet, songs), 1, false, { events += "back" }, { events += "shuffle $it" }, { events += "song $it" }, {})
            }
        }
        compose.onNodeWithText("Second").assertIsSelected()
        compose.onNodeWithText("Third").assertIsNotSelected().performClick()
        compose.onNodeWithContentDescription("Shuffle").assertIsOff().performClick()
        compose.onNodeWithContentDescription("Back to playlists").performClick()
        assertEquals(listOf("song 2", "shuffle true", "back"), events)
    }

    private fun phoneSongsScreen(access: Access, all: List<Song>?, shown: List<Song> = all.orEmpty(), search: String = "", here: List<Song> = all.orEmpty()) =
        compose.setContent {
            PaperTheme {
                PhoneSongsScreen(
                    access, all, here, shown, search, SongOrder.TITLE, current = "2", shuffle = false, onSearch = { events += "search $it" },
                    onOrder = { events += "order $it" }, onShuffle = { events += "shuffle $it" }, onSong = { events += "song $it" },
                    onAllow = { events += "allow" }, onFolders = { events += "folders" },
                )
            }
        }

    @Test fun `the phone's songs are searched, sorted and played from here`() {
        phoneSongsScreen(Access.ALLOWED, songs)
        compose.onNodeWithText("Second").assertIsSelected()
        compose.onNodeWithText("First").performClick()
        compose.onNodeWithContentDescription("Search your songs").performTextInput("a")
        compose.onNodeWithContentDescription("Sort").performClick()
        compose.onNodeWithText("Artist").performClick()
        assertEquals(listOf("song 0", "search a", "order ARTIST"), events)
    }

    @Test fun `the phone is asked first, in words`() {
        phoneSongsScreen(Access.ASK, null)
        compose.onNodeWithText("Allow").performClick()
        assertEquals(listOf("allow"), events)
        compose.onNodeWithContentDescription("Search your songs").assertDoesNotExist()
    }

    @Test fun `refused for good, it points at the settings`() {
        phoneSongsScreen(Access.BLOCKED, null)
        compose.onNodeWithText("Open settings").performClick()
        assertEquals(listOf("allow"), events)
    }

    @Test fun `no music and no match are said in words`() {
        phoneSongsScreen(Access.ALLOWED, emptyList())
        compose.onNodeWithText("No music found on this phone.").assertExists()
    }

    @Test fun `nothing like the words typed`() {
        phoneSongsScreen(Access.ALLOWED, songs, emptyList(), "xyz")
        compose.onNodeWithText("No songs match “xyz”.").assertExists()
    }

    @Test fun `the player bar plays, skips and opens the full player`() {
        compose.setContent {
            PaperTheme { PlayerBar(now(), Progress(), { events += "open" }, { events += "pause" }, { events += "next" }, {}) }
        }
        compose.onNodeWithContentDescription("Pause").performClick()
        compose.onNodeWithContentDescription("Next").performClick()
        compose.onNodeWithText("First").performClick()
        assertEquals(listOf("pause", "next", "open"), events)
    }

    @Test fun `the player bar says when the songs' platform stopped it`() {
        compose.setContent { PaperTheme { PlayerBar(now(playing = false, failed = true), Progress(), {}, { events += "play" }, {}, {}) } }
        compose.onNodeWithText("Stopped: YouTube isn't sending the songs").assertExists()
        compose.onNodeWithContentDescription("Play").performClick()
        assertEquals(listOf("play"), events)
    }

    @Test fun `the full player says why the songs stopped`() {
        fullPlayer(now(playing = false, failed = true).copy(problem = "HTTP 403: Forbidden"))
        compose.onNodeWithText("Stopped: YouTube isn't sending the songs").assertExists()
        compose.onNodeWithText("Why: HTTP 403: Forbidden").assertExists()
    }

    @Test fun `a song that plays shows no reason`() {
        fullPlayer(now().copy(problem = "HTTP 403: Forbidden"))
        compose.onNodeWithText("Why: HTTP 403: Forbidden").assertDoesNotExist()
    }

    @Test fun `a phone song that can't be played isn't blamed on YouTube`() {
        val gone = Song("content://media/external/audio/media/7", "Gone", "")
        compose.setContent { PaperTheme { PlayerBar(now(gone, playing = false, failed = true), Progress(), {}, {}, {}, {}) } }
        compose.onNodeWithText("Stopped: the song can't be played").assertExists()
    }

    @Test fun `every control of the full player`() {
        fullPlayer(now())
        listOf("Shuffle", "Previous", "Pause", "Next", "Repeat", "Close the player").forEach {
            compose.onNodeWithContentDescription(it).performClick()
        }
        compose.onNode(hasScrollAction()).performScrollToNode(hasText("Third"))
        compose.onNodeWithText("Third").performClick()
        assertEquals(listOf("shuffle true", "previous", "play", "next", "repeat", "close", "song 2"), events)
    }

    @Test fun `a web song is liked with the heart, and a liked one shows it`() {
        fullPlayer(now(), liked = false)
        compose.onNodeWithContentDescription("Like").assertIsOff().performClick()
        assertEquals(listOf("like"), events)
    }

    @Test fun `a liked song's heart is on`() {
        fullPlayer(now(), liked = true)
        compose.onNodeWithContentDescription("Like").assertIsOn()
    }

    @Test fun `a phone song has no heart`() {
        fullPlayer(now(), liked = null)
        compose.onNodeWithContentDescription("Like").assertDoesNotExist()
    }

    @Test fun `the liked songs are the first playlist, once there are some, and can't be removed`() {
        playlistsScreen(liked = 2)
        compose.onNodeWithText("2 songs").assertExists()
        compose.onNodeWithContentDescription("Remove Liked songs").assertDoesNotExist()
        compose.onNodeWithText("Liked songs").performClick()
        assertEquals(listOf("open Liked songs"), events)
    }

    @Test fun `no liked songs, no row for them`() {
        playlistsScreen(liked = 0)
        compose.onNodeWithText("Liked songs").assertDoesNotExist()
    }

    @Test fun `the full player starts a radio`() {
        fullPlayer(now())
        compose.onNodeWithText("Radio").performClick()
        assertEquals(listOf("radio"), events)
    }

    @Test fun `what is playing is saved, and unsaved, with the icon at the top`() {
        fullPlayer(now(), radio = null, saved = false)
        compose.onNodeWithContentDescription("Save to Playlists").assertIsOff().performClick()
        assertEquals(listOf("save"), events)
    }

    @Test fun `a saved one shows it in the icon, not in words`() {
        fullPlayer(now(), radio = null, saved = true)
        compose.onNodeWithContentDescription("Save to Playlists").assertIsOn()
        compose.onNodeWithText("Saved").assertDoesNotExist()
    }

    @Test fun `a phone song has no radio, and a radio's problem is said in words`() {
        fullPlayer(now(), radio = null, radioMessage = "Can't reach the site.")
        compose.onNodeWithText("Radio").assertDoesNotExist()
        compose.onNodeWithContentDescription("Save to Playlists").assertDoesNotExist()
        compose.onNodeWithText("Can't reach the site.").assertExists()
    }

    @Test fun `dragging the seek bar jumps once, on release`() {
        fullPlayer(now(), Progress(50_000, 200_000))
        compose.onNodeWithText("0:50").assertExists()
        compose.onNodeWithText("3:20").assertExists()
        val bar = compose.onNodeWithContentDescription("Position in the song")
        bar.performTouchInput {
            down(center)
            moveTo(percentOffset(0.6f, 0.5f))
            moveTo(percentOffset(0.75f, 0.5f))
        }
        assertEquals(emptyList<String>(), events)
        bar.performTouchInput { up() }
        assertEquals(listOf("seek"), events)
        assertTrue("$sought", sought in 140_000..165_000)
    }

    @Test fun `sliding the player bar's line jumps once, on release, and a tap there opens the player`() {
        compose.setContent {
            PaperTheme { PlayerBar(now(), Progress(50_000, 200_000), { events += "open" }, {}, {}, { events += "seek"; sought = it }) }
        }
        val line = compose.onNodeWithContentDescription("Position in the song")
        line.performTouchInput {
            down(center)
            moveTo(percentOffset(0.6f, 0.5f))
            moveTo(percentOffset(0.75f, 0.5f))
        }
        compose.onNodeWithText("2:30 of 3:20").assertExists()
        assertEquals(emptyList<String>(), events)
        line.performTouchInput { up() }
        compose.onNodeWithText("Ann Lee").assertExists()
        assertEquals(listOf("seek"), events)
        assertTrue("$sought", sought in 145_000..155_000)
        line.performTouchInput { click() }
        assertEquals(listOf("seek", "open"), events)
    }

    private fun swipePage(next: Int = 0) =
        compose.setContent {
            PaperTheme {
                SwipeDownToClose(true, { events += "close" }) {
                    Box(Modifier.testTag("page")) {
                        FullPlayer(now(), Progress(), List(next) { it + 1 to Song("$it", "Song $it", "") }, {}, {}, {}, {}, {}, {}, {}, {})
                    }
                }
            }
        }

    private fun pageTop() = compose.onNodeWithTag("page").fetchSemanticsNode().boundsInRoot.top

    /** In small steps, so slow that it isn't a flick. */
    private fun TouchInjectionScope.slowly(by: Float) = repeat(20) { moveBy(Offset(0f, by / 20), 50) }

    @Test fun `the full player follows a swipe down and closes`() {
        swipePage()
        compose.onNodeWithTag("page").performTouchInput {
            down(center)
            slowly(height * 0.4f)
        }
        val moved = pageTop() / compose.onRoot().fetchSemanticsNode().size.height
        assertTrue("$moved", moved in 0.35f..0.41f)
        assertEquals(emptyList<String>(), events)
        compose.onRoot().performTouchInput { up() }
        compose.waitForIdle()
        assertEquals(listOf("close"), events)
    }

    @Test fun `a flick closes it too, and a short pull goes back up`() {
        swipePage()
        compose.onNodeWithTag("page").performTouchInput {
            down(center)
            slowly(height * 0.12f)
            advanceEventTime(300)
            up()
        }
        compose.waitForIdle()
        assertEquals(emptyList<String>(), events)
        assertEquals(0f, pageTop())
        compose.onNodeWithTag("page").performTouchInput { swipe(center, center + Offset(0f, height * 0.15f), 80) }
        compose.waitForIdle()
        assertEquals(listOf("close"), events)
    }

    @Test fun `scrolling back up the songs to come doesn't close it`() {
        swipePage(next = 40)
        compose.onNode(hasScrollAction()).performScrollToIndex(4)
        compose.onRoot().performTouchInput { swipe(Offset(centerX, height * 0.1f), Offset(centerX, height * 0.95f), 400) }
        compose.waitForIdle()
        assertEquals(emptyList<String>(), events)
        assertEquals(0f, pageTop())
    }

    @Test fun `the top bar changes the page and leads to the folders and updates`() {
        compose.setContent { PaperTheme { TopBar(false, { events += "songs $it" }, { events += "folders" }, { events += "updates" }) } }
        compose.onNodeWithText("Playlists").assertIsSelected()
        compose.onNodeWithText("Songs").performClick()
        compose.onNodeWithContentDescription("Menu").performClick()
        compose.onNodeWithText("Music folders").performClick()
        compose.onNodeWithText("Music folders").assertDoesNotExist()
        compose.onNodeWithContentDescription("Menu").performClick()
        compose.onNodeWithText("Updates").performClick()
        assertEquals(listOf("songs true", "folders", "updates"), events)
    }

    @Test fun `folders are chosen, and opened to choose inside them`() {
        val rock = MusicFolder("m:Music/Rock/", "Rock", "Music", 2, emptyList())
        val music = MusicFolder("m:Music/", "Music", "", 3, listOf(rock))
        var chosen by mutableStateOf(emptySet<String>())
        compose.setContent {
            PaperTheme {
                FoldersScreen(Access.ALLOWED, 5, listOf(music), chosen, { events += "back" }, { events += "all" }, { events += "toggle ${it.name}" }, {})
            }
        }
        compose.onNodeWithText("All music on this phone").assertIsOn()
        compose.onNodeWithText("Rock").assertDoesNotExist()
        compose.onNodeWithContentDescription("Folders in Music").performClick()
        compose.onNodeWithText("Rock").assertIsOff().performClick()
        compose.onNodeWithText("Music").performClick()
        chosen = setOf(music.path)
        compose.onNodeWithText("Music").assertIsOn()
        compose.onNodeWithText("Rock").assertDoesNotExist()
        compose.onNodeWithText("All music on this phone").assertIsOff().performClick()
        compose.onNodeWithContentDescription("Back").performClick()
        assertEquals(listOf("toggle Rock", "toggle Music", "all", "back"), events)
    }

    @Test fun `no music in the chosen folders offers to choose others`() {
        phoneSongsScreen(Access.ALLOWED, songs, emptyList(), here = emptyList())
        compose.onNodeWithText("Choose folders").performClick()
        assertEquals(listOf("folders"), events)
    }

    @Test fun `a chosen folder inside another is in sight`() {
        val rock = MusicFolder("m:Music/Rock/", "Rock", "Music", 2, emptyList())
        compose.setContent {
            PaperTheme { FoldersScreen(Access.ALLOWED, 5, listOf(MusicFolder("m:Music/", "Music", "", 3, listOf(rock))), setOf(rock.path), {}, {}, {}, {}) }
        }
        compose.onNodeWithText("Rock").assertIsOn()
        compose.onNodeWithText("Music").assertIsOff()
    }
}
