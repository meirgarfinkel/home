// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException

/** A playlist on screen. No songs yet means it is loading, unless there is an error. */
data class OpenPlaylist(
    val saved: SavedPlaylist,
    val songs: List<Song>? = null,
    val error: String? = null,
)

class PlaylistsModel(app: Application) : AndroidViewModel(app) {
    private val store = PlaylistStore(File(app.filesDir, "playlists.tsv"))
    private var loading: Job? = null

    var saved by mutableStateOf(store.load())
        private set
    var open by mutableStateOf<OpenPlaylist?>(null)
        private set
    var adding by mutableStateOf(false)
        private set
    var message by mutableStateOf<String?>(null)
        private set

    /** Loaded and waiting for the player, which is only connected while the app is on screen. */
    var toPlay by mutableStateOf<OpenPlaylist?>(null)

    fun add(text: String, onAdded: () -> Unit) {
        if (adding) return
        val link = WebSources.playlistLink(text)
        message =
            when {
                link == null -> "That isn't a playlist link"
                saved.any { it.link == link } -> "That playlist is already saved"
                else -> null
            }
        if (link == null || message != null) return
        adding = true
        viewModelScope.launch {
            try {
                val name = withContext(Dispatchers.IO) { source(link).playlistName(link) }
                change(saved + SavedPlaylist(link, name))
                onAdded()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                message = explain(e, link)
            } finally {
                adding = false
            }
        }
    }

    fun remove(playlist: SavedPlaylist) = change(saved - playlist)

    private fun change(playlists: List<SavedPlaylist>) {
        store.save(playlists)
        saved = playlists
    }

    /** Shows songs that are already in the player. */
    fun show(playlist: SavedPlaylist, songs: List<Song>) {
        close()
        open = OpenPlaylist(playlist, songs)
    }

    fun loadAndPlay(playlist: SavedPlaylist) {
        close()
        open = OpenPlaylist(playlist)
        loading =
            viewModelScope.launch {
                try {
                    val songs = withContext(Dispatchers.IO) { source(playlist.link).playlist(playlist.link).songs }
                    val loaded = OpenPlaylist(playlist, songs, if (songs.isEmpty()) "This playlist is empty" else null)
                    open = loaded
                    if (songs.isNotEmpty()) toPlay = loaded
                } catch (e: CancellationException) {
                    throw e
                } catch (e: Exception) {
                    open = OpenPlaylist(playlist, error = explain(e, playlist.link))
                }
            }
    }

    fun close() {
        loading?.cancel()
        toPlay = null
        open = null
        message = null
    }

    private fun source(link: String) = WebSources.of(link) ?: error("No platform for $link")

    private fun explain(e: Exception, link: String): String {
        val name = WebSources.of(link)?.name ?: "The site"
        return if (e is IOException) {
            "Can't reach $name. Check the connection and try again."
        } else {
            "$name wouldn't open that playlist. It has to be public or unlisted."
        }
    }
}
