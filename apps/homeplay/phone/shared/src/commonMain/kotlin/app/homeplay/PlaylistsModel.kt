// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch


/**
 * A playlist on screen. No songs yet means it is loading, unless there is an error. An [endless] one reads more near
 * its end.
 */
data class OpenPlaylist(
    val saved: SavedPlaylist,
    val songs: List<Song>? = null,
    val error: String? = null,
    val endless: Boolean = false,
    val readingMore: Boolean = false,
    val moreError: String? = null,
)

/** A song's radio, read and waiting for the player. */
data class Radio(val link: String, val name: String, val songs: List<Song>)

/** Songs found by the [words]. No songs yet means it is searching, unless there is an error. */
data class Found(val words: String, val songs: List<Song>? = null, val error: String? = null)

/** The Playlists page's state: the saved playlists, the one open, a search and a radio being read. */
class PlaylistsModel(private val store: PlaylistStore, private val viewModelScope: CoroutineScope, private val likes: LikedStore) {
    private var loading: Job? = null
    private var searching: Job? = null
    private var readingMore: Job? = null

    var saved by mutableStateOf(store.load())
        private set
    var open by mutableStateOf<OpenPlaylist?>(null)
        private set
    var message by mutableStateOf<String?>(null)
        private set

    /** Newest first. */
    var liked by mutableStateOf(likes.loadLiked())
        private set

    var found by mutableStateOf<Found?>(null)
        private set
    var startingRadio by mutableStateOf(false)
        private set
    var radioMessage by mutableStateOf<String?>(null)
        private set

    /** Read and waiting for the player. */
    var toRadio by mutableStateOf<Radio?>(null)

    /** Loaded and waiting for the player, which is only connected while the app is on screen. */
    var toPlay by mutableStateOf<OpenPlaylist?>(null)

    /** A playlist link opens and plays, not yet saved; anything else is searched for. */
    fun submit(text: String) {
        val words = text.trim()
        if (words.isEmpty()) return
        val link = WebSources.playlistLink(words)
        when {
            link != null -> {
                clearSearch()
                loadAndPlay(saved.firstOrNull { it.link == link } ?: SavedPlaylist(link, "Playlist"))
            }
            words.contains("://") -> message = "That isn't a playlist link"
            else -> search(words)
        }
    }

    private fun search(words: String) {
        searching?.cancel()
        message = null
        found = Found(words)
        searching =
            viewModelScope.launch {
                found =
                    try {
                        Found(words, WebSources.search(words))
                    } catch (e: CancellationException) {
                        throw e
                    } catch (e: Exception) {
                        Found(words, error = "Can't reach the site. Check the connection and try again.")
                    }
            }
    }

    /** Reads the song's radio for the player; it is named after the song. */
    fun radio(song: Song) {
        val link = WebSources.radioLink(song.address) ?: return
        if (startingRadio) return
        startingRadio = true
        radioMessage = null
        viewModelScope.launch {
            try {
                val songs = source(link).playlist(link).songs
                toRadio = Radio(link, "${song.title} radio", songs)
            } catch (e: CancellationException) {
                throw e
            } catch (e: WebProblem) {
                radioMessage = explain(e, link)
            } catch (e: Exception) {
                radioMessage = "${source(link).name} has no radio for this song."
            } finally {
                startingRadio = false
            }
        }
    }

    /** Problems about the radio belong to the song they were about. */
    fun forgetRadioMessage() {
        radioMessage = null
    }

    fun clearSearch() {
        searching?.cancel()
        found = null
    }

    fun isSaved(link: String?) = saved.any { it.link == link }

    /** Kept in Playlists under the [name] it plays by, or taken off again. */
    fun toggleSave(link: String, name: String) {
        if (!saveable(link)) return
        change(if (isSaved(link)) saved.filter { it.link != link } else saved + SavedPlaylist(link, name))
    }

    fun remove(playlist: SavedPlaylist) = change(saved - playlist)

    /** Renamed (a blank [name] keeps the old one) and put at [place]: 1 is the top, past either end the nearest end. */
    fun edit(playlist: SavedPlaylist, name: String, place: Int) {
        if (playlist !in saved) return
        val edited = playlist.copy(name = name.trim().ifEmpty { playlist.name })
        val others = saved - playlist
        change(others.toMutableList().apply { add((place - 1).coerceIn(0, others.size), edited) })
    }

    fun isLiked(song: Song) = liked.any { it.address == song.address }

    /** Liked, or no longer. */
    fun like(song: Song) {
        val songs = if (isLiked(song)) liked.filter { it.address != song.address } else listOf(song) + liked
        likes.saveLiked(songs)
        liked = songs
    }

    private fun change(playlists: List<SavedPlaylist>) {
        store.save(playlists)
        saved = playlists
    }

    /** Shows songs that are already in the player. */
    fun show(playlist: SavedPlaylist, songs: List<Song>) {
        close()
        open = OpenPlaylist(playlist, songs, endless = WebSources.endless(playlist.link))
    }

    /** The open playlist's songs as the player now has them, when it added some. */
    fun follow(songs: List<Song>) {
        open = open?.copy(songs = songs)
    }

    /** The next songs of an endless playlist; none new is its end. */
    fun more() {
        val now = open ?: return
        val songs = now.songs ?: return
        if (!now.endless || now.readingMore || songs.isEmpty()) return
        open = now.copy(readingMore = true, moreError = null)
        readingMore =
            viewModelScope.launch {
                try {
                    val read = source(now.saved.link).more(now.saved.link, wanderFrom(songs))
                    val had = open?.songs ?: return@launch
                    val fresh = nextSongs(had, read)
                    open = open?.copy(songs = had + fresh, endless = fresh.isNotEmpty(), readingMore = false)
                } catch (e: CancellationException) {
                    throw e
                } catch (e: Exception) {
                    open = open?.copy(readingMore = false, moreError = explain(e, now.saved.link))
                }
            }
    }

    fun loadAndPlay(playlist: SavedPlaylist) {
        close()
        if (playlist.link == LIKED) {
            open = OpenPlaylist(playlist, liked, if (liked.isEmpty()) "No liked songs yet" else null)
            if (liked.isNotEmpty()) toPlay = open
            return
        }
        open = OpenPlaylist(playlist)
        loading =
            viewModelScope.launch {
                try {
                    val read = source(playlist.link).playlist(playlist.link)
                    val songs = if (WebSources.endless(playlist.link)) nextSongs(emptyList(), read.songs) else read.songs
                    // A saved one keeps the name it was saved by; one opened from a link takes the platform's
                    val named = if (isSaved(playlist.link) || read.name.isBlank()) playlist else playlist.copy(name = read.name)
                    val loaded =
                        OpenPlaylist(named, songs, if (songs.isEmpty()) "This playlist is empty" else null, endless = WebSources.endless(playlist.link))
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
        readingMore?.cancel()
        toPlay = null
        open = null
        message = null
    }

    private fun source(link: String) = WebSources.of(link) ?: error("No platform for $link")

    private fun explain(e: Exception, link: String): String {
        val name = WebSources.of(link)?.name ?: "The site"
        return if (e is WebProblem) {
            "Can't reach $name. Check the connection and try again."
        } else {
            "$name wouldn't open that playlist. It has to be public or unlisted."
        }
    }
}
