// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Shader
import android.net.Uri
import android.view.View
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.performClick
import androidx.compose.ui.unit.dp
import androidx.media3.common.Player
import androidx.compose.runtime.CompositionLocalProvider
import app.home.paper.PaperTheme
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowDialog
import java.io.File

/** Draws each screen, day and night, into build/screens/ to be looked at: ./gradlew test -Pscreens */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], qualifiers = "w411dp-h891dp-420dpi")
class ScreenPictures {
    @get:Rule val compose = createComposeRule()

    private val folder = System.getProperty("screens").orEmpty()

    @Before fun onlyWhenAsked() = assumeTrue(folder.isNotEmpty())

    /** Made-up covers, as files on the phone would have them. */
    private fun cover(name: String, from: Int, to: Int): String {
        val picture = Bitmap.createBitmap(600, 600, Bitmap.Config.ARGB_8888)
        val paint = Paint().apply { shader = LinearGradient(0f, 0f, 600f, 600f, from, to, Shader.TileMode.CLAMP) }
        Canvas(picture).drawRect(0f, 0f, 600f, 600f, paint)
        Canvas(picture).drawCircle(400f, 260f, 120f, Paint().apply { color = Color.argb(90, 255, 255, 255) })
        val file = File(folder, "$name.cover").apply { parentFile?.mkdirs() }
        file.outputStream().use { picture.compress(Bitmap.CompressFormat.PNG, 100, it) }
        return "content://test/$name".also {
            shadowOf(RuntimeEnvironment.getApplication().contentResolver).registerInputStreamSupplier(Uri.parse(it)) { file.inputStream() }
        }
    }

    private val songs by lazy {
        listOf(
            Song("https://www.youtube.com/watch?v=1", "Morning light", "Ann Lee", cover = cover("a", 0xFF355C7D.toInt(), 0xFFF67280.toInt())),
            Song("2", "A long walk home through the quiet streets of town", "Sam Porter", cover = cover("b", 0xFF2A9D8F.toInt(), 0xFFE9C46A.toInt())),
            Song("3", "Paper boats", "Ann Lee", cover = cover("c", 0xFF6D597A.toInt(), 0xFFE56B6F.toInt())),
            Song("4", "שיר של בוקר", "Sam Porter"),
            Song("5", "Recording 12", ""),
        ) + List(12) { Song("${it + 6}", "Song number ${it + 6}", "The Porters") }
    }
    private val lists = listOf("Morning mix", "Songs for the road", "שירי שבת", "Focus").map { SavedPlaylist(it, it) }

    private fun now(failed: Boolean = false) = Now("Morning mix", "Morning mix", 0, songs[0], !failed, failed, shuffle = true, repeat = Repeat.OFF)

    private fun draw(name: String, before: () -> Unit = {}, screen: @Composable () -> Unit) {
        lateinit var page: View
        compose.setContent {
            page = LocalView.current.rootView
            PaperTheme { CompositionLocalProvider(LocalPictures provides Covers.get(androidx.test.core.app.ApplicationProvider.getApplicationContext())) { screen() } }
        }
        before()
        Thread.sleep(600) // (the covers are read beside the test's clock)
        compose.waitForIdle()
        compose.runOnIdle {
            val night = if (RuntimeEnvironment.getQualifiers().contains("-night")) "night" else "day"
            val shown = if (name == "remove") ShadowDialog.getLatestDialog().window!!.decorView else page
            val picture = Bitmap.createBitmap(shown.width, shown.height, Bitmap.Config.ARGB_8888)
            shown.draw(Canvas(picture))
            File(folder, "$name-$night.png").outputStream().use { picture.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
    }

    @Composable
    private fun Home(first: Boolean, failed: Boolean = false, content: @Composable () -> Unit) {
        Column(Modifier.padding(top = 24.dp)) {
            TopBar(!first, {}, {}, {})
            Box(Modifier.weight(1f)) { content() }
            PlayerBar(now(failed), Progress(70_000, 200_000), {}, {}, {}, {})
        }
    }

    // (the dialog's card over the page, as the dialog shows it: Robolectric never settles with a text field in a dialog)
    @Composable
    private fun Editing() =
        Box {
            Home(true) { Playlists() }
            Box(Modifier.fillMaxSize().background(androidx.compose.ui.graphics.Color.Black.copy(alpha = 0.5f)), Alignment.Center) {
                EditPlaylistCard(lists[1], 2, lists.size, { _, _ -> }, {})
            }
        }

    @Composable
    private fun Playlists(message: String? = null) = PlaylistsScreen(lists, "Morning mix", message, null, {}, {}, {}, {}, {}, { _, _, _ -> }, liked = 24)

    @Composable
    private fun Phone(access: Access = Access.ALLOWED) =
        PhoneSongsScreen(access, songs, songs, songs, "", SongOrder.TITLE, "3", false, {}, {}, {}, {}, {}, {})

    @Composable
    private fun Full(radio: RadioState? = RadioState.RADIO, saved: Boolean? = null) =
        FullPlayer(now(), Progress(70_000, 200_000), songs.drop(1).mapIndexed { i, s -> i + 1 to s }, {}, {}, {}, {}, {}, {}, {}, {},
            radio = radio, saved = saved, liked = true)

    @Composable
    private fun Search() =
        PlaylistsScreen(lists, null, null, Found("morning", songs.take(5)), {}, {}, {}, {}, {}, { _, _, _ -> })

    @Test fun playlists() = draw("playlists") { Home(true) { Playlists() } }

    @Test fun problem() = draw("problem") { Home(true, failed = true) { Playlists("That isn't a playlist link") } }

    @Test fun songs() = draw("songs") { Home(false) { Phone() } }

    @Test fun asking() = draw("asking") { Home(false) { Phone(Access.ASK) } }

    @Test fun playlist() = draw("playlist") { PlaylistScreen(OpenPlaylist(lists[0], songs), 0, true, {}, {}, {}, {}, saved = true) }

    @Composable
    private fun Folders() {
        val inside = listOf("Ann Lee", "Sam Porter").map { MusicFolder("m:Music/$it/", it, "Music", 24, emptyList()) }
        val music = MusicFolder("m:Music/", "Music", "", 60, inside)
        val voice = MusicFolder("m:Voice/", "Voice notes", "Chats/Media", 1, emptyList())
        val card = MusicFolder("c:Albums/", "Albums", "SD card", 340, inside.map { it.copy(path = "c" + it.path) })
        FoldersScreen(Access.ALLOWED, 401, listOf(card, voice, music), setOf("c:Albums/", "m:Music/Ann Lee/"), {}, {}, {}, {}, Modifier.padding(top = 24.dp))
    }

    @Test fun folders() = draw("folders") { Folders() }

    @Test @Config(qualifiers = "+night") fun foldersAtNight() = draw("folders") { Folders() }

    @Test fun full() = draw("full") { Full() }

    @Test fun radio() = draw("radio") { Full(null, saved = false) }

    @Test fun search() = draw("search") { Home(true) { Search() } }

    @Test @Config(qualifiers = "+night") fun searchAtNight() = draw("search") { Home(true) { Search() } }

    @Test fun remove() = draw("remove", { compose.onNodeWithContentDescription("Remove Focus").performClick() }) { Playlists() }

    @Test fun edit() = draw("edit") { Editing() }

    @Test @Config(qualifiers = "+night") fun playlistsAtNight() = draw("playlists") { Home(true) { Playlists() } }

    @Test @Config(qualifiers = "+night") fun songsAtNight() = draw("songs") { Home(false) { Phone() } }

    @Test @Config(qualifiers = "+night") fun fullAtNight() = draw("full") { Full() }

    @Test @Config(qualifiers = "+night") fun removeAtNight() =
        draw("remove", { compose.onNodeWithContentDescription("Remove Focus").performClick() }) { Playlists() }

    @Test @Config(qualifiers = "+night") fun editAtNight() =
        draw("edit") { Editing() }

    @Test @Config(qualifiers = "w891dp-h411dp-land") fun fullOnItsSide() = draw("full-side") { Full() }
}
