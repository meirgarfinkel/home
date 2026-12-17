// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.tween
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalFocusManager
import app.home.paper.LocalPaper
import app.home.paper.paperPage
import kotlinx.coroutines.delay

/**
 * The phone's player, as the screens see it: what it plays and what it can be told. Its values are Compose state, so
 * the screens follow them. Each phone has its own (Android's media session, the iPhone's AVQueuePlayer).
 */
interface Playback {
    val now: Now?
    val progress: Progress
    val next: List<Pair<Int, Song>>
    val shuffle: Boolean

    /** The songs in the queue, in their own order. */
    fun songs(): List<Song>

    /** Plays [songs] from [index] on. If they are already the player's, it only goes to that song. */
    fun play(queue: String, name: String, songs: List<Song>, index: Int)

    /** The radio plays after the song playing, which goes on: the rest of the queue is replaced. */
    fun startRadio(radio: Radio)

    /** At the end of the queue. */
    fun add(songs: List<Song>)

    fun playPause()

    fun next()

    fun previous()

    fun seek(positionMs: Long)

    fun shuffle(on: Boolean)

    fun repeat(mode: Repeat)

    /** Plays the queue's song at [index]. */
    fun jump(index: Int)

    /** Reads how far into the song it is again; called twice a second while it plays. */
    fun tick()
}

/** The pages only one phone has: Android's Songs page (the phone's own music), its music folders, and Updates. */
interface PhonePages {
    @Composable
    fun Songs(playback: Playback, onFolders: () -> Unit)

    @Composable
    fun Folders(onBack: () -> Unit)

    @Composable
    fun Updates(onBack: () -> Unit)
}

/** The system's back gesture or button does [onBack], while [enabled]. */
@Composable
expect fun Back(enabled: Boolean = true, onBack: () -> Unit)

private enum class Tab { PLAYLISTS, SONGS }

/** HomePlay: its bar, the Playlists page (and on Android the Songs page), the player bar and the full player. */
@Composable
fun HomePlayApp(playback: Playback, playlists: PlaylistsModel, phone: PhonePages? = null) {
    val now = playback.now
    val toPlay = playlists.toPlay
    LaunchedEffect(playback, toPlay) {
        if (toPlay != null) {
            val songs = toPlay.songs.orEmpty()
            playback.play(toPlay.saved.link, toPlay.saved.name, songs, if (playback.shuffle) songs.indices.random() else 0)
            playlists.toPlay = null
        }
    }
    val toRadio = playlists.toRadio
    LaunchedEffect(playback, toRadio) {
        if (toRadio != null) {
            playback.startRadio(toRadio)
            playlists.toRadio = null
        }
    }
    // The open playlist that is playing shows the songs the player has added, and gives it those it read itself
    val open = playlists.open
    LaunchedEffect(playback, open?.songs?.size, now?.queue, playback.next) {
        val songs = open?.songs
        if (songs == null || now?.queue != open.saved.link) return@LaunchedEffect
        val playing = playback.songs()
        val extra = newSongs(playing, songs)
        when {
            extra.isNotEmpty() && songs.size > playing.size -> playback.add(extra)
            playing.size > songs.size -> playlists.follow(playing)
        }
    }
    LaunchedEffect(now?.song?.address) { playlists.forgetRadioMessage() }
    LaunchedEffect(playback, now?.playing) {
        while (now?.playing == true) {
            playback.tick()
            delay(500)
        }
    }
    val openPlaylist: (SavedPlaylist) -> Unit = {
        if (now?.queue == it.link) playlists.show(it, playback.songs()) else playlists.loadAndPlay(it)
    }
    var tab by rememberSaveable { mutableStateOf(Tab.PLAYLISTS) }
    var folders by rememberSaveable { mutableStateOf(false) }
    var updates by rememberSaveable { mutableStateOf(false) }
    var full by rememberSaveable { mutableStateOf(false) }
    // The field under the full player lets go, or coming back to the app would open the keyboard over the player
    val focus = LocalFocusManager.current
    LaunchedEffect(full) { if (full) focus.clearFocus(force = true) }
    Box(Modifier.fillMaxSize()) {
        Column(Modifier.safeDrawingPadding()) {
            if (open == null && !folders && !updates) {
                TopBar(
                    songs = if (phone == null) null else tab == Tab.SONGS,
                    onSongs = { tab = if (it) Tab.SONGS else Tab.PLAYLISTS },
                    onFolders = { folders = true },
                    onUpdates = { updates = true },
                )
            }
            Box(Modifier.weight(1f)) {
                when {
                    updates && phone != null -> {
                        Back { updates = false }
                        phone.Updates(onBack = { updates = false })
                    }
                    folders && phone != null -> {
                        Back { folders = false }
                        phone.Folders(onBack = { folders = false })
                    }
                    open != null -> {
                        Back { playlists.close() }
                        PlaylistScreen(
                            open = open,
                            currentIndex = now?.takeIf { it.queue == open.saved.link }?.index,
                            shuffle = playback.shuffle,
                            onBack = playlists::close,
                            onShuffle = playback::shuffle,
                            onSong = { playback.play(open.saved.link, open.saved.name, open.songs.orEmpty(), it) },
                            onMore = playlists::more,
                            saved = if (saveable(open.saved.link)) playlists.isSaved(open.saved.link) else null,
                            onSave = { playlists.toggleSave(open.saved.link, open.saved.name) },
                        )
                    }
                    tab == Tab.SONGS && phone != null -> phone.Songs(playback, onFolders = { folders = true })
                    else ->
                        PlaylistsScreen(
                            saved = playlists.saved,
                            nowQueue = now?.queue,
                            message = playlists.message,
                            found = playlists.found,
                            onSubmit = playlists::submit,
                            onClearSearch = playlists::clearSearch,
                            onFound = { playback.play(it.address, it.title, listOf(it), 0) },
                            onOpen = openPlaylist,
                            onRemove = { playlists.remove(it) },
                            onEdit = playlists::edit,
                            liked = playlists.liked.size,
                        )
                }
            }
            now?.let { PlayerBar(it, playback.progress, { full = true }, playback::playPause, playback::next, playback::seek) }
        }
        AnimatedVisibility(full && now != null, enter = slideInVertically(tween(220)) { it }, exit = slideOutVertically(tween(180)) { it }) {
            Back(full) { full = false }
            SwipeDownToClose(full, { full = false }) {
                // (the empty pointerInput keeps taps that miss its buttons from reaching the screen under it)
                Box(Modifier.paperPage(LocalPaper.current).pointerInput(Unit) {}.safeDrawingPadding()) {
                    now?.let {
                        FullPlayer(
                            now = it,
                            progress = playback.progress,
                            next = playback.next,
                            onClose = { full = false },
                            onSeek = playback::seek,
                            onPrevious = playback::previous,
                            onPlayPause = playback::playPause,
                            onNext = playback::next,
                            onShuffle = playback::shuffle,
                            onRepeat = { playback.repeat(nextRepeat(it.repeat)) },
                            onSong = playback::jump,
                            radio = radioState(it, playlists.startingRadio),
                            radioMessage = playlists.radioMessage,
                            onRadio = { playlists.radio(it.song) },
                            saved = if (saveable(it.queue)) playlists.isSaved(it.queue) else null,
                            onSave = { it.queue?.let { link -> playlists.toggleSave(link, it.queueName) } },
                            liked = if (likeable(it.song)) playlists.isLiked(it.song) else null,
                            onLike = { playlists.like(it.song) },
                        )
                    }
                }
            }
        }
    }
}
