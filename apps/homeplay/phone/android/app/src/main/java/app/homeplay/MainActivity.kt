// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import android.Manifest
import android.app.Application
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import app.home.paper.PaperTheme
import com.google.common.util.concurrent.ListenableFuture
import java.io.File

private val MUSIC = if (Build.VERSION.SDK_INT >= 33) Manifest.permission.READ_MEDIA_AUDIO else Manifest.permission.READ_EXTERNAL_STORAGE

/** The playlists' state lives as long as the app's screen, not just this activity. */
class PlaylistsHolder(app: Application) : AndroidViewModel(app) {
    private val store = FilePlaylistStore(File(app.filesDir, "playlists.tsv"))
    val model = PlaylistsModel(store, viewModelScope, store)
}

class MainActivity : ComponentActivity() {
    private val playlists by viewModels<PlaylistsHolder>()
    private val phone by viewModels<PhoneSongsModel>()
    private var connecting: ListenableFuture<MediaController>? = null
    private val playback = ControllerPlayback()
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
        setContent {
            PaperTheme {
                CompositionLocalProvider(LocalPictures provides Covers.get(this)) {
                    HomePlayApp(playback, playlists.model, AndroidPages())
                }
            }
        }
    }

    override fun onStart() {
        super.onStart()
        checkAccess()
        val token = SessionToken(this, ComponentName(this, PlaybackService::class.java))
        val future = MediaController.Builder(this, token).buildAsync()
        connecting = future
        future.addListener({
            if (connecting === future) runCatching { future.get() }.getOrNull()?.let(playback::connect)
        }, ContextCompat.getMainExecutor(this))
    }

    override fun onStop() {
        playback.connect(null)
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

    /** The Songs page, the music folders and Updates: Android's own. */
    private inner class AndroidPages : PhonePages {
        @Composable
        override fun Songs(playback: Playback, onFolders: () -> Unit) =
            PhoneSongsScreen(
                access = access,
                all = phone.all,
                here = phone.here,
                shown = phone.shown,
                search = phone.search,
                order = phone.order,
                current = playback.now?.takeIf { it.queue == PHONE }?.song?.address,
                shuffle = playback.shuffle,
                onSearch = { phone.search = it },
                onOrder = phone::sort,
                onShuffle = playback::shuffle,
                onSong = { playback.play(PHONE, "Songs", phone.shown, it) },
                onAllow = ::allow,
                onFolders = onFolders,
            )

        @Composable
        override fun Folders(onBack: () -> Unit) =
            FoldersScreen(
                access = access,
                songs = phone.all?.size,
                folders = phone.folders,
                chosen = phone.chosen,
                onBack = onBack,
                onAll = phone::chooseAll,
                onToggle = phone::toggle,
                onAllow = ::allow,
            )

        @Composable
        override fun Updates(onBack: () -> Unit) = UpdatesScreen(onBack = onBack)
    }
}
