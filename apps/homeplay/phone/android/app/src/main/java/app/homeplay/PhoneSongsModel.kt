// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import android.app.Application
import android.content.Context
import android.database.ContentObserver
import android.os.Handler
import android.os.Looper
import android.provider.MediaStore
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.edit
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** The phone's songs, from the folders chosen, searched and sorted, kept current while files come and go. */
class PhoneSongsModel(private val app: Application) : AndroidViewModel(app) {
    private val settings = app.getSharedPreferences("settings", Context.MODE_PRIVATE)
    private var loading: Job? = null
    private var watcher: ContentObserver? = null

    /** Null until they have been read. */
    var all by mutableStateOf<List<Song>?>(null)
        private set
    var search by mutableStateOf("")
    var order by mutableStateOf(SongOrder.entries.firstOrNull { it.name == settings.getString("order", null) } ?: SongOrder.TITLE)
        private set

    /** The folders to play from; none chosen means all of them. */
    var chosen by mutableStateOf(settings.getStringSet("folders", null).orEmpty().toSet())
        private set
    val folders by derivedStateOf { musicFolders(all.orEmpty(), chosen) }
    val here by derivedStateOf { inFolders(all.orEmpty(), chosen) }
    val shown by derivedStateOf { arranged(here, search, order) }

    fun toggle(folder: MusicFolder) = choose(toggled(chosen, folder.path, folders))

    fun chooseAll() = choose(emptySet())

    private fun choose(paths: Set<String>) {
        chosen = paths
        settings.edit { putStringSet("folders", paths) }
    }

    fun sort(by: SongOrder) {
        order = by
        settings.edit { putString("order", by.name) }
    }

    /** Once the app may see the music: reads it, and again whenever it changes. */
    fun start() {
        if (watcher != null) return
        val changes =
            object : ContentObserver(Handler(Looper.getMainLooper())) {
                override fun onChange(selfChange: Boolean) = read(after = 1000) // (a copied album is many changes)
            }
        app.contentResolver.registerContentObserver(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, true, changes)
        watcher = changes
        read(after = 0)
    }

    private fun read(after: Long) {
        loading?.cancel()
        loading =
            viewModelScope.launch {
                delay(after)
                all = withContext(Dispatchers.IO) { runCatching { phoneSongs(app.contentResolver) } }.getOrDefault(all.orEmpty())
            }
    }

    override fun onCleared() {
        watcher?.let(app.contentResolver::unregisterContentObserver)
    }
}
