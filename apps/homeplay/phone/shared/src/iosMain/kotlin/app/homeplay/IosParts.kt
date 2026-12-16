// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.remember
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.window.ComposeUIViewController
import app.home.paper.PaperTheme
import io.ktor.client.request.get
import io.ktor.client.statement.readRawBytes
import io.ktor.http.isSuccess
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.MainScope
import org.jetbrains.compose.resources.decodeToImageBitmap
import platform.Foundation.NSUserDefaults
import platform.UIKit.UIViewController

/** The saved playlists and the liked songs in the app's own settings. */
class DefaultsPlaylistStore : PlaylistStore, LikedStore {
    private val defaults = NSUserDefaults.standardUserDefaults

    override fun load() = savedOf(defaults.stringForKey(KEY).orEmpty())

    override fun save(playlists: List<SavedPlaylist>) = defaults.setObject(textOf(playlists), KEY)

    override fun loadLiked() = likedOf(defaults.stringForKey(LIKED_KEY).orEmpty())

    override fun saveLiked(songs: List<Song>) = defaults.setObject(textOfLiked(songs), LIKED_KEY)

    private companion object {
        const val KEY = "playlists"
        const val LIKED_KEY = "liked"
    }
}

/** The songs' pictures from the web, the last ones kept in memory. */
class WebPictures : Pictures {
    private val web = webClient()
    private val kept = LinkedHashMap<String, ImageBitmap>()

    override fun ready(address: String, px: Int) = kept[address]

    override suspend fun load(address: String, px: Int): ImageBitmap? {
        kept[address]?.let { return it }
        val large = if (px > 300) WebSources.largeCover(address) else null
        val picture = large?.let { picture(it) } ?: picture(address) ?: return null
        kept[address] = picture
        while (kept.size > 60) kept.remove(kept.keys.first())
        return picture
    }

    private suspend fun picture(address: String): ImageBitmap? =
        try {
            val answer = web.get(address)
            if (answer.status.isSuccess()) answer.readRawBytes().decodeToImageBitmap() else null
        } catch (e: Exception) {
            null // (no picture, no connection: the note is shown)
        }
}

private val scope: CoroutineScope = MainScope()
private val playback by lazy { IosPlayback() }
private val playlists by lazy { DefaultsPlaylistStore().let { PlaylistsModel(it, scope, it) } }
private val pictures by lazy { WebPictures() }

/** The whole app, for the iPhone app's Swift to show. */
@Suppress("FunctionName", "unused")
fun MainViewController(): UIViewController =
    ComposeUIViewController {
        PaperTheme {
            CompositionLocalProvider(LocalPictures provides remember { pictures }) {
                HomePlayApp(playback, playlists)
            }
        }
    }
