// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.clickable
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.home.shell.LocalPaper
import app.home.shell.PaperButton
import app.home.shell.PaperDialog
import app.home.shell.PaperField
import app.home.shell.PaperMenu
import app.home.shell.PaperMenuChoice
import app.home.shell.Pebble
import app.home.shell.R as Shared

@Composable
fun PlaylistsScreen(
    saved: List<SavedPlaylist>,
    nowQueue: String?,
    adding: Boolean,
    message: String?,
    onAdd: (text: String, onAdded: () -> Unit) -> Unit,
    onOpen: (SavedPlaylist) -> Unit,
    onRemove: (SavedPlaylist) -> Unit,
    modifier: Modifier = Modifier,
) {
    val look = LocalPaper.current
    var text by rememberSaveable { mutableStateOf("") }
    var removing by remember { mutableStateOf<SavedPlaylist?>(null) }
    val add = { if (!adding && text.isNotBlank()) onAdd(text) { text = "" } }
    Column(modifier.fillMaxSize()) {
        Row(Modifier.padding(16.dp, 12.dp), Arrangement.spacedBy(10.dp), Alignment.CenterVertically) {
            PaperField(
                text,
                { text = it },
                "Paste a playlist link",
                Modifier.weight(1f),
                onClear = { text = "" },
                keyboard = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done),
                actions = KeyboardActions { add() },
            )
            PaperButton(if (adding) "Adding" else "Add", add, primary = true, enabled = !adding && text.isNotBlank())
        }
        if (message != null) Problem(message)
        if (saved.isEmpty()) Note("No playlists yet. In YouTube Music, share a playlist, copy its link and paste it here.")
        LazyColumn(contentPadding = PaddingValues(8.dp, 0.dp, 8.dp, 8.dp)) {
            items(saved, key = { it.link }) { playlist ->
                Row(Modifier.fillMaxWidth().clickable { onOpen(playlist) }.padding(start = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        playlist.name,
                        Modifier.weight(1f).padding(vertical = 16.dp),
                        color = if (playlist.link == nowQueue) look.accentText else look.ink,
                        style = look.body,
                    )
                    Pebble(Shared.drawable.ic_x, "Remove ${playlist.name}", { removing = playlist }, size = 32.dp)
                }
            }
        }
    }
    removing?.let { playlist ->
        PaperDialog(
            "Remove ${playlist.name}?",
            "It's only removed from this list. The playlist itself stays as it is.",
            "Remove",
            onConfirm = {
                onRemove(playlist)
                removing = null
            },
            onDismiss = { removing = null },
        )
    }
}

@Composable
fun PlaylistScreen(
    open: OpenPlaylist,
    currentIndex: Int?,
    shuffle: Boolean,
    onBack: () -> Unit,
    onShuffle: (Boolean) -> Unit,
    onSong: (Int) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(12.dp, 8.dp), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
            Pebble(Shared.drawable.ic_arrow_left, "Back to playlists", onBack)
            Text(
                open.saved.name,
                Modifier.weight(1f).semantics { heading() },
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                style = LocalPaper.current.title,
            )
            Pebble(R.drawable.ic_shuffle, "Shuffle", { onShuffle(!shuffle) }, on = shuffle)
        }
        when {
            open.error != null -> Problem(open.error)
            open.songs == null -> Note("Loading the songs...")
            else -> Songs(open.songs, currentIndex, onSong)
        }
    }
}

/** Whether the app may see the phone's music: yes, not asked yet, or refused so that only the phone's settings help. */
enum class Access { ALLOWED, ASK, BLOCKED }

@Composable
fun PhoneSongsScreen(
    access: Access,
    all: List<Song>?,
    shown: List<Song>,
    search: String,
    order: SongOrder,
    current: String?,
    shuffle: Boolean,
    onSearch: (String) -> Unit,
    onOrder: (SongOrder) -> Unit,
    onShuffle: (Boolean) -> Unit,
    onSong: (Int) -> Unit,
    onAllow: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier.fillMaxSize()) {
        when {
            access != Access.ALLOWED -> Asking(access, onAllow)
            all == null -> Note("Finding your music...")
            all.isEmpty() -> Note("No music found on this phone.")
            else -> {
                Row(Modifier.padding(start = 16.dp, top = 12.dp, end = 12.dp, bottom = 12.dp), Arrangement.spacedBy(4.dp), Alignment.CenterVertically) {
                    val keyboard = LocalSoftwareKeyboardController.current
                    PaperField(
                        search,
                        onSearch,
                        "Search your songs",
                        Modifier.weight(1f).padding(end = 4.dp),
                        Shared.drawable.ic_search,
                        { onSearch("") },
                        KeyboardOptions(imeAction = ImeAction.Search),
                        KeyboardActions { keyboard?.hide() },
                    )
                    Pebble(R.drawable.ic_shuffle, "Shuffle", { onShuffle(!shuffle) }, on = shuffle)
                    Sort(order, onOrder)
                }
                if (shown.isEmpty()) Note("No songs match “${search.trim()}”.")
                Songs(shown, shown.indexOfFirst { it.address == current }.takeIf { it >= 0 }, onSong, order)
            }
        }
    }
}

@Composable
private fun Sort(order: SongOrder, onOrder: (SongOrder) -> Unit) {
    var open by remember { mutableStateOf(false) }
    Box {
        Pebble(R.drawable.ic_sort, "Sort", { open = true }, state = "By ${order.label.lowercase()}")
        PaperMenu(open, { open = false }) {
            SongOrder.entries.forEach {
                PaperMenuChoice(it.label, it == order) {
                    onOrder(it)
                    open = false
                }
            }
        }
    }
}

@Composable
private fun Asking(access: Access, onAllow: () -> Unit) {
    Column(Modifier.fillMaxSize().padding(32.dp), Arrangement.Center, Alignment.CenterHorizontally) {
        Text(
            if (access == Access.ASK) {
                "HomePlay can play the music that is already on your phone. Allow it to find it."
            } else {
                "HomePlay isn't allowed to see your music. In the phone's settings, under Permissions, allow Music and audio."
            },
            Modifier.widthIn(max = 420.dp).padding(bottom = 24.dp),
            style = LocalPaper.current.body,
            textAlign = TextAlign.Center,
        )
        PaperButton(if (access == Access.ASK) "Allow" else "Open settings", onAllow, primary = true)
    }
}

/** The songs, starting near the current one. A new [arrangement] starts again at the top. */
@Composable
private fun Songs(songs: List<Song>, current: Int?, onSong: (Int) -> Unit, arrangement: Any? = null) {
    val start = rememberSaveable(arrangement, saver = LazyListState.Saver) {
        LazyListState(((current ?: 0) - 2).coerceAtLeast(0))
    }
    LazyColumn(state = start, contentPadding = PaddingValues(8.dp, 0.dp, 8.dp, 8.dp)) {
        itemsIndexed(songs) { index, song -> SongRow(song, index == current) { onSong(index) } }
    }
}

@Composable
fun SongRow(song: Song, current: Boolean, onClick: () -> Unit) {
    val look = LocalPaper.current
    Row(
        Modifier.fillMaxWidth().selectable(current, onClick = onClick).heightIn(min = 60.dp).padding(8.dp, 6.dp),
        Arrangement.spacedBy(12.dp),
        Alignment.CenterVertically,
    ) {
        Cover(song.cover, 46.dp, look.rowRadius)
        Column(Modifier.weight(1f)) {
            Text(song.title, color = if (current) look.accentText else look.ink, maxLines = 1, overflow = TextOverflow.Ellipsis, style = look.body)
            if (song.artist.isNotEmpty()) {
                Text(song.artist, color = look.muted, maxLines = 1, overflow = TextOverflow.Ellipsis, style = look.small)
            }
        }
    }
}

@Composable
private fun Note(text: String) = Text(text, Modifier.padding(20.dp, 8.dp), color = LocalPaper.current.muted, style = LocalPaper.current.body)

@Composable
private fun Problem(text: String) =
    Text(text, Modifier.padding(20.dp, 0.dp, 20.dp, 12.dp), color = MaterialTheme.colorScheme.error, style = LocalPaper.current.body)
