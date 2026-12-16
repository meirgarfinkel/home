// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import android.Manifest
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.tween
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.media3.common.MediaMetadata
import androidx.media3.common.Player
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import app.home.paper.LocalPaper
import app.home.paper.PaperTheme
import app.home.paper.paperPage
import com.google.common.util.concurrent.ListenableFuture
import kotlinx.coroutines.delay

private enum class Tab { PLAYLISTS, SONGS }

private val MUSIC = if (Build.VERSION.SDK_INT >= 33) Manifest.permission.READ_MEDIA_AUDIO else Manifest.permission.READ_EXTERNAL_STORAGE

class MainActivity : ComponentActivity() {
    private val playlists by viewModels<PlaylistsModel>()
    private val phone by viewModels<PhoneSongsModel>()
    private var connecting: ListenableFuture<MediaController>? = null
    private var player by mutableStateOf<MediaController?>(null)
    private var now by mutableStateOf<Now?>(null)
    private var next by mutableStateOf<List<Pair<Int, Song>>>(emptyList())
    private var progress by mutableStateOf(Progress())
    private var access by mutableStateOf(Access.ASK)

    private val asking =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { allowed ->
            // Refused, and Android won't show its question again: only its settings help
            if (!allowed && !shouldShowRequestPermissionRationale(MUSIC)) access = Access.BLOCKED
            checkAccess()
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent { PaperTheme { App() } }
    }

    override fun onStart() {
        super.onStart()
        checkAccess()
        val token = SessionToken(this, ComponentName(this, PlaybackService::class.java))
        val future = MediaController.Builder(this, token).buildAsync()
        connecting = future
        future.addListener({
            if (connecting === future) runCatching { future.get() }.getOrNull()?.let(::connected)
        }, ContextCompat.getMainExecutor(this))
    }

    override fun onStop() {
        player = null
        connecting?.let(MediaController::releaseFuture)
        connecting = null
        super.onStop()
    }

    private fun checkAccess() {
        if (checkSelfPermission(MUSIC) == PackageManager.PERMISSION_GRANTED) {
            access = Access.ALLOWED
            phone.start()
        } else if (access == Access.ALLOWED) {
            access = Access.ASK
        }
    }

    private fun allow() =
        if (access == Access.BLOCKED) {
            startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null)))
        } else {
            asking.launch(MUSIC)
        }

    private fun connected(controller: MediaController) {
        fun queue() {
            val comes = upNext(controller.currentTimeline, controller.currentMediaItemIndex, controller.repeatMode, controller.shuffleModeEnabled)
            next = comes.map { it to songOf(controller.getMediaItemAt(it)) }
        }
        controller.addListener(
            object : Player.Listener {
                override fun onEvents(player: Player, events: Player.Events) {
                    now = nowOf(controller)
                    progress = progressOf(controller)
                    if (events.containsAny(Player.EVENT_TIMELINE_CHANGED, Player.EVENT_MEDIA_ITEM_TRANSITION, Player.EVENT_POSITION_DISCONTINUITY,
                            Player.EVENT_REPEAT_MODE_CHANGED, Player.EVENT_SHUFFLE_MODE_ENABLED_CHANGED)) queue()
                }
            },
        )
        now = nowOf(controller)
        progress = progressOf(controller)
        queue()
        player = controller
    }

    private fun open(playlist: SavedPlaylist) {
        val controller = player
        if (controller != null && now?.queue == playlist.link) {
            playlists.show(playlist, List(controller.mediaItemCount) { songOf(controller.getMediaItemAt(it)) })
        } else {
            playlists.loadAndPlay(playlist)
        }
    }

    /** Plays [songs] from [index] on. If they are already the player's, it only goes to that song. */
    private fun play(queue: String, name: String, songs: List<Song>, index: Int) {
        val controller = player ?: return
        if (now?.queue == queue && controller.holds(songs)) {
            controller.seekTo(index, 0)
        } else {
            // The address goes along as the description, to know what is playing when the app is reopened
            controller.setMediaItems(songs.map(::itemOf), index, 0)
            controller.playlistMetadata = MediaMetadata.Builder().setTitle(name).setDescription(queue).build()
        }
        controller.prepare()
        controller.play()
    }

    /** The radio plays after the song playing, which goes on: the rest of the queue is replaced. */
    private fun startRadio(controller: MediaController, radio: Radio) {
        val current = controller.currentMediaItemIndex
        if (controller.mediaItemCount == 0 || current < 0) return
        val song = songOf(controller.getMediaItemAt(current))
        controller.removeMediaItems(current + 1, controller.mediaItemCount)
        controller.removeMediaItems(0, current)
        controller.addMediaItems(nextSongs(listOf(song), radio.songs).map(::itemOf))
        controller.playlistMetadata = MediaMetadata.Builder().setTitle(radio.name).setDescription(radio.link).build()
    }

    private fun playPause(controller: MediaController) {
        if (now?.playing == true) {
            controller.pause()
            return
        }
        if (controller.playbackState == Player.STATE_IDLE) controller.prepare()
        if (controller.playbackState == Player.STATE_ENDED) {
            controller.seekTo(controller.currentTimeline.getFirstWindowIndex(controller.shuffleModeEnabled), 0)
        }
        controller.play()
    }

    @Composable
    private fun App() {
        val controller = player
        val toPlay = playlists.toPlay
        LaunchedEffect(controller, toPlay) {
            if (controller != null && toPlay != null) {
                val songs = toPlay.songs.orEmpty()
                play(toPlay.saved.link, toPlay.saved.name, songs, if (controller.shuffleModeEnabled) songs.indices.random() else 0)
                playlists.toPlay = null
            }
        }
        val toRadio = playlists.toRadio
        LaunchedEffect(controller, toRadio) {
            if (controller != null && toRadio != null) {
                startRadio(controller, toRadio)
                playlists.toRadio = null
            }
        }
        // The open playlist that is playing shows the songs the player has added, and gives it those it read itself
        val open = playlists.open
        LaunchedEffect(controller, open?.songs?.size, now?.queue, next) {
            val songs = open?.songs
            if (controller == null || songs == null || now?.queue != open.saved.link) return@LaunchedEffect
            val playing = List(controller.mediaItemCount) { songOf(controller.getMediaItemAt(it)) }
            val extra = newSongs(playing, songs)
            when {
                extra.isNotEmpty() && songs.size > playing.size -> controller.addMediaItems(extra.map(::itemOf))
                playing.size > songs.size -> playlists.follow(playing)
            }
        }
        LaunchedEffect(now?.song?.address) { playlists.forgetRadioMessage() }
        LaunchedEffect(controller, now?.playing) {
            while (controller != null && now?.playing == true) {
                progress = progressOf(controller)
                delay(500)
            }
        }
        // Kept here because the player only reports it once it has a song
        var shuffle by remember(controller) { mutableStateOf(controller?.shuffleModeEnabled == true) }
        LaunchedEffect(now?.shuffle) { now?.let { shuffle = it.shuffle } }
        val onShuffle: (Boolean) -> Unit = {
            if (controller != null) {
                controller.shuffleModeEnabled = it
                shuffle = it
            }
        }
        val seek: (Long) -> Unit = {
            controller?.seekTo(it)
            progress = progress.copy(positionMs = it)
        }
        var tab by rememberSaveable { mutableStateOf(Tab.PLAYLISTS) }
        var folders by rememberSaveable { mutableStateOf(false) }
        var updates by rememberSaveable { mutableStateOf(false) }
        var full by rememberSaveable { mutableStateOf(false) }
        Box(Modifier.fillMaxSize()) {
            Column(Modifier.safeDrawingPadding()) {
                if (open == null && !folders && !updates) {
                    TopBar(tab == Tab.SONGS, { tab = if (it) Tab.SONGS else Tab.PLAYLISTS }, { folders = true }, { updates = true })
                }
                Box(Modifier.weight(1f)) {
                    when {
                        updates -> {
                            BackHandler { updates = false }
                            UpdatesScreen(onBack = { updates = false })
                        }
                        folders -> {
                            BackHandler { folders = false }
                            FoldersScreen(
                                access = access,
                                songs = phone.all?.size,
                                folders = phone.folders,
                                chosen = phone.chosen,
                                onBack = { folders = false },
                                onAll = phone::chooseAll,
                                onToggle = phone::toggle,
                                onAllow = ::allow,
                            )
                        }
                        open != null -> {
                            BackHandler { playlists.close() }
                            PlaylistScreen(
                                open = open,
                                currentIndex = now?.takeIf { it.queue == open.saved.link }?.index,
                                shuffle = shuffle,
                                onBack = playlists::close,
                                onShuffle = onShuffle,
                                onSong = { play(open.saved.link, open.saved.name, open.songs.orEmpty(), it) },
                                onMore = playlists::more,
                            )
                        }
                        tab == Tab.PLAYLISTS ->
                            PlaylistsScreen(
                                saved = playlists.saved,
                                nowQueue = now?.queue,
                                adding = playlists.adding,
                                message = playlists.message,
                                found = playlists.found,
                                onSubmit = playlists::submit,
                                onClearSearch = playlists::clearSearch,
                                onFound = { play(it.address, it.title, listOf(it), 0) },
                                onOpen = ::open,
                                onRemove = { playlists.remove(it) },
                            )
                        else ->
                            PhoneSongsScreen(
                                access = access,
                                all = phone.all,
                                here = phone.here,
                                shown = phone.shown,
                                search = phone.search,
                                order = phone.order,
                                current = now?.takeIf { it.queue == PHONE }?.song?.address,
                                shuffle = shuffle,
                                onSearch = { phone.search = it },
                                onOrder = phone::sort,
                                onShuffle = onShuffle,
                                onSong = { play(PHONE, "Songs", phone.shown, it) },
                                onAllow = ::allow,
                                onFolders = { folders = true },
                            )
                    }
                }
                now?.let { PlayerBar(it, progress, { full = true }, { controller?.let(::playPause) }, { controller?.seekToNextMediaItem() }, seek) }
            }
            AnimatedVisibility(full && now != null, enter = slideInVertically(tween(220)) { it }, exit = slideOutVertically(tween(180)) { it }) {
                BackHandler(full) { full = false }
                SwipeDownToClose(full, { full = false }) {
                    // (the empty pointerInput keeps taps that miss its buttons from reaching the screen under it)
                    Box(Modifier.paperPage(LocalPaper.current).pointerInput(Unit) {}.safeDrawingPadding()) {
                        now?.let {
                            FullPlayer(
                                now = it,
                                progress = progress,
                                next = next,
                                onClose = { full = false },
                                onSeek = seek,
                                onPrevious = { controller?.seekToPrevious() },
                                onPlayPause = { controller?.let(::playPause) },
                                onNext = { controller?.seekToNextMediaItem() },
                                onShuffle = onShuffle,
                                onRepeat = { controller?.run { repeatMode = nextRepeat(repeatMode) } },
                                onSong = { index ->
                                    controller?.run {
                                        seekTo(index, 0)
                                        prepare() // (after a failure the player has stopped)
                                        play()
                                    }
                                },
                                radio = radioState(it, playlists.saved, playlists.startingRadio, playlists.adding),
                                radioMessage = playlists.radioMessage ?: playlists.message.takeIf { _ -> WebSources.endless(it.queue) },
                                onRadio = { playlists.radio(it.song) },
                                onSave = { it.queue?.let { link -> playlists.add(link) {} } },
                            )
                        }
                    }
                }
            }
        }
    }
}
