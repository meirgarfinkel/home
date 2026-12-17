// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import app.home.paper.resources.ic_arrow_left
import app.homeplay.resources.ic_down
import app.homeplay.resources.ic_pencil
import app.homeplay.resources.ic_up
import app.homeplay.resources.ic_launcher_foreground
import app.homeplay.resources.ic_list_plus
import app.homeplay.resources.ic_list_check
import app.homeplay.resources.ic_menu
import app.home.paper.resources.ic_search
import app.homeplay.resources.ic_shuffle
import app.homeplay.resources.ic_sort
import app.home.paper.resources.ic_x
import app.homeplay.resources.Res
import app.home.paper.resources.Res as PaperRes
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.LocalMinimumInteractiveComponentSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.minimumInteractiveComponentSize
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.graphics.Color
import org.jetbrains.compose.resources.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.home.paper.LocalPaper
import app.home.paper.PaperButton
import app.home.paper.PaperDialog
import app.home.paper.PaperDialogCard
import androidx.compose.ui.window.Dialog
import app.home.paper.PaperField
import app.home.paper.PaperMenu
import app.home.paper.PaperMenuAction
import app.home.paper.PaperMenuChoice
import app.home.paper.PaperTick
import app.home.paper.Pebble
import app.home.paper.Segmented
import app.home.paper.paperSheet

@Composable
fun PlaylistsScreen(
    saved: List<SavedPlaylist>,
    nowQueue: String?,
    message: String?,
    found: Found?,
    onSubmit: (text: String) -> Unit,
    onClearSearch: () -> Unit,
    onFound: (Song) -> Unit,
    onOpen: (SavedPlaylist) -> Unit,
    onRemove: (SavedPlaylist) -> Unit,
    onEdit: (SavedPlaylist, name: String, place: Int) -> Unit,
    liked: Int = 0,
    modifier: Modifier = Modifier,
) {
    val look = LocalPaper.current
    var text by rememberSaveable { mutableStateOf("") }
    var removing by remember { mutableStateOf<SavedPlaylist?>(null) }
    var editing by remember { mutableStateOf<SavedPlaylist?>(null) }
    val submit = {
        // A link opens its playlist, and is cleared; words stay, above what they found
        if (WebSources.playlistLink(text) != null) {
            onSubmit(text)
            text = ""
        } else if (text.isNotBlank()) {
            onSubmit(text)
        }
    }
    Column(modifier.fillMaxSize()) {
        PaperField(
            text,
            { text = it },
            "Search songs, or paste a playlist link",
            Modifier.padding(16.dp, 12.dp).fillMaxWidth(),
            icon = PaperRes.drawable.ic_search,
            onClear = {
                text = ""
                onClearSearch()
            },
            keyboard = KeyboardOptions(imeAction = ImeAction.Search),
            actions = KeyboardActions { submit() },
        )
        if (message != null) Problem(message)
        if (found != null) {
            FoundSongs(found, onFound)
            return@Column
        }
        if (saved.isEmpty() && liked == 0) Note("No playlists yet. Search for a song, or in YouTube Music share a playlist, copy its link and paste it here.")
        LazyColumn(contentPadding = PaddingValues(8.dp, 0.dp, 8.dp, 8.dp)) {
            // The liked songs come first, once there are some; they are emptied by unliking, never removed
            if (liked > 0) {
                item(key = LIKED) {
                    Row(Modifier.fillMaxWidth().clickable { onOpen(LIKED_PLAYLIST) }.padding(horizontal = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            LIKED_PLAYLIST.name,
                            Modifier.weight(1f).padding(vertical = 16.dp),
                            color = if (nowQueue == LIKED) look.accentText else look.ink,
                            style = look.body,
                        )
                        Text(if (liked == 1) "1 song" else "$liked songs", color = look.muted, style = look.small)
                    }
                }
            }
            items(saved, key = { it.link }) { playlist ->
                Row(Modifier.fillMaxWidth().clickable { onOpen(playlist) }.padding(start = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        playlist.name,
                        Modifier.weight(1f).padding(vertical = 16.dp),
                        color = if (playlist.link == nowQueue) look.accentText else look.ink,
                        style = look.body,
                    )
                    Pebble(Res.drawable.ic_pencil, "Edit ${playlist.name}", { editing = playlist }, size = 32.dp)
                    Pebble(PaperRes.drawable.ic_x, "Remove ${playlist.name}", { removing = playlist }, size = 32.dp)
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
    editing?.let { playlist ->
        EditPlaylist(playlist, saved.indexOf(playlist) + 1, saved.size, onSave = { name, place ->
            onEdit(playlist, name, place)
            editing = null
        }, onDismiss = { editing = null })
    }
}

/** A saved playlist's name and its place in the list (1 is the top, under Liked songs), changed together. */
@Composable
private fun EditPlaylist(playlist: SavedPlaylist, place: Int, count: Int, onSave: (name: String, place: Int) -> Unit, onDismiss: () -> Unit) =
    Dialog(onDismissRequest = onDismiss) { EditPlaylistCard(playlist, place, count, onSave, onDismiss) }

/** [EditPlaylist]'s card, on its own (the tests' Robolectric never settles with a text field in a dialog's window). */
@Composable
fun EditPlaylistCard(playlist: SavedPlaylist, place: Int, count: Int, onSave: (name: String, place: Int) -> Unit, onDismiss: () -> Unit) {
    val look = LocalPaper.current
    var name by remember { mutableStateOf(playlist.name) }
    var typed by remember { mutableStateOf(place.toString()) }
    val chosen = (typed.toIntOrNull() ?: place).coerceIn(1, count)
    val save = { onSave(name, chosen) }
    PaperDialogCard("Edit playlist", "Save", save, onDismiss) {
        Text("Name", Modifier.padding(top = 16.dp, bottom = 6.dp), color = look.muted, style = look.small)
        PaperField(
            name,
            { name = it },
            "Name",
            Modifier.fillMaxWidth(),
            onClear = { name = "" },
            keyboard = KeyboardOptions(imeAction = if (count > 1) ImeAction.Next else ImeAction.Done),
            actions = KeyboardActions(onDone = { save() }),
        )
        if (count > 1) {
            Text("Place in the list", Modifier.padding(top = 16.dp, bottom = 6.dp), color = look.muted, style = look.small)
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Pebble(Res.drawable.ic_up, "Move up", { typed = (chosen - 1).coerceAtLeast(1).toString() }, enabled = chosen > 1)
                PaperField(
                    typed,
                    { typed = it.filter(Char::isDigit).take(4) },
                    "Place",
                    Modifier.width(76.dp),
                    keyboard = KeyboardOptions(keyboardType = KeyboardType.Number, imeAction = ImeAction.Done),
                    actions = KeyboardActions(onDone = { save() }),
                )
                Pebble(Res.drawable.ic_down, "Move down", { typed = (chosen + 1).coerceAtMost(count).toString() }, enabled = chosen < count)
                Text("of $count", color = look.muted, style = look.body)
            }
        }
        Spacer(Modifier.padding(bottom = 20.dp))
    }
}

@Composable
private fun FoundSongs(found: Found, onFound: (Song) -> Unit) {
    val look = LocalPaper.current
    when {
        found.error != null -> Problem(found.error)
        found.songs == null -> Note("Searching...")
        found.songs.isEmpty() -> Note("No songs found for “${found.words}”")
        else -> {
            Text("Songs for “${found.words}”", Modifier.padding(20.dp, 4.dp, 20.dp, 4.dp).semantics { heading() }, color = look.muted, style = look.ui)
            LazyColumn(contentPadding = PaddingValues(8.dp, 0.dp, 8.dp, 8.dp)) {
                items(found.songs) { song -> SongRow(song, false) { onFound(song) } }
            }
        }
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
    onMore: () -> Unit,
    saved: Boolean? = null,
    onSave: () -> Unit = {},
    modifier: Modifier = Modifier,
) {
    Column(modifier.fillMaxSize()) {
        PageHeading(open.saved.name, "Back to playlists", onBack) {
            if (saved != null) SaveControl(saved, onSave)
            Pebble(Res.drawable.ic_shuffle, "Shuffle", { onShuffle(!shuffle) }, on = shuffle)
        }
        when {
            open.error != null -> Problem(open.error)
            open.songs == null -> Note("Loading the songs...")
            else ->
                Songs(open.songs, currentIndex, onSong, onNearEnd = onMore.takeIf { open.endless }) {
                    if (open.readingMore) Note("Reading more...")
                    open.moreError?.let { Problem(it) }
                }
        }
    }
}

/** Keeps what is open or playing in Playlists, or takes it off; [saved] shows in the icon itself. */
@Composable
fun SaveControl(saved: Boolean, onSave: () -> Unit) =
    Pebble(
        if (saved) Res.drawable.ic_list_check else Res.drawable.ic_list_plus,
        "Save to Playlists",
        onSave,
        on = saved,
        state = if (saved) "Saved" else "Not saved",
    )

/** The app's own bar: its icon, the pages (when there is a Songs page: [songs] isn't null), and the menu. */
@Composable
fun TopBar(songs: Boolean?, onSongs: (Boolean) -> Unit, onFolders: () -> Unit, onUpdates: () -> Unit) {
    var menu by remember { mutableStateOf(false) }
    // On a sheet of its own, with the same room around and inside it as HomePix's bar
    Row(
        Modifier.padding(10.dp, 12.dp, 10.dp, 0.dp).fillMaxWidth().paperSheet().padding(8.dp),
        Arrangement.spacedBy(10.dp),
        Alignment.CenterVertically,
    ) {
        // The launcher's own drawing, whose middle two thirds are what a launcher shows
        Box(Modifier.size(40.dp).clip(CircleShape).background(Color(0xFF17454F)), Alignment.Center) {
            Image(painterResource(Res.drawable.ic_launcher_foreground), null, Modifier.requiredSize(60.dp))
        }
        if (songs == null) {
            Text("HomePlay", Modifier.weight(1f), style = LocalPaper.current.title)
            return@Row
        }
        Segmented(listOf(false to "Playlists", true to "Songs"), songs, onSongs, Modifier.weight(1f))
        Box {
            // Without this the button takes 48 dp, and stands further from the sheet's edge than the icon does
            CompositionLocalProvider(LocalMinimumInteractiveComponentSize provides 0.dp) {
                Pebble(Res.drawable.ic_menu, "Menu", { menu = true })
            }
            PaperMenu(menu, { menu = false }) {
                PaperMenuAction("Music folders") {
                    menu = false
                    onFolders()
                }
                PaperMenuAction("Updates") {
                    menu = false
                    onUpdates()
                }
            }
        }
    }
}

/** Which of the phone's folders the Songs page plays from. */
@Composable
fun FoldersScreen(
    access: Access,
    songs: Int?,
    folders: List<MusicFolder>,
    chosen: Set<String>,
    onBack: () -> Unit,
    onAll: () -> Unit,
    onToggle: (MusicFolder) -> Unit,
    onAllow: () -> Unit,
    modifier: Modifier = Modifier,
) {
    // Open from the start: those around a chosen one, so that it can be seen
    var open by rememberSaveable {
        mutableStateOf(chosen.flatMap { path -> path.indices.filter { path[it] == '/' && it < path.lastIndex }.map { path.take(it + 1) } }.distinct())
    }
    Column(modifier.fillMaxSize()) {
        PageHeading("Music folders", "Back", onBack)
        when {
            access != Access.ALLOWED -> Asking(access, onAllow)
            songs == null -> Note("Finding your music...")
            songs == 0 -> Note("No music found on this phone.")
            else -> {
                // A chosen folder brings along those inside it, so they aren't listed under it
                fun rows(of: List<MusicFolder>, depth: Int): List<Pair<MusicFolder, Int>> =
                    of.flatMap { listOf(it to depth) + if (it.path in open && it.path !in chosen) rows(it.inside, depth + 1) else emptyList() }
                Note("The Songs page shows and plays the music in the folders you choose.")
                LazyColumn(contentPadding = PaddingValues(8.dp, 0.dp, 8.dp, 8.dp)) {
                    item { FolderRow("All music on this phone", count(songs), chosen.isEmpty(), onAll) }
                    items(rows(folders, 0), key = { (folder, _) -> folder.path }) { (folder, depth) ->
                        val on = folder.path in chosen
                        val about = count(folder.songs) + if (folder.where.isEmpty() || depth > 0) "" else ", in ${folder.where}"
                        FolderRow(folder.name, about, on, { onToggle(folder) }, depth) {
                            if (folder.inside.isNotEmpty() && !on) {
                                val shown = folder.path in open
                                Pebble(
                                    Res.drawable.ic_down,
                                    "Folders in ${folder.name}",
                                    { open = if (shown) open - folder.path else open + folder.path },
                                    Modifier.rotate(if (shown) 180f else 0f),
                                    size = 32.dp,
                                    state = if (shown) "Shown" else "Hidden",
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

private fun count(songs: Int) = if (songs == 1) "1 song" else "$songs songs"

@Composable
private fun FolderRow(name: String, about: String, on: Boolean, onClick: () -> Unit, depth: Int = 0, more: @Composable () -> Unit = {}) {
    val look = LocalPaper.current
    Row(Modifier.fillMaxWidth().padding(start = 24.dp * depth), verticalAlignment = Alignment.CenterVertically) {
        Row(
            Modifier.weight(1f).toggleable(on, role = Role.Checkbox) { onClick() }.heightIn(min = 60.dp).padding(12.dp, 6.dp),
            Arrangement.spacedBy(14.dp),
            Alignment.CenterVertically,
        ) {
            PaperTick(on)
            Column(Modifier.weight(1f)) {
                Text(name, color = look.ink, maxLines = 1, overflow = TextOverflow.Ellipsis, style = look.body)
                Text(about, color = look.muted, maxLines = 1, overflow = TextOverflow.Ellipsis, style = look.small)
            }
        }
        more()
    }
}

/** Whether the app may see the phone's music: yes, not asked yet, or refused so that only the phone's settings help. */
enum class Access { ALLOWED, ASK, BLOCKED }

/** [all] the phone's songs, those in the folders chosen ([here]), and those of them [shown] for what is typed. */
@Composable
fun PhoneSongsScreen(
    access: Access,
    all: List<Song>?,
    here: List<Song>,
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
    onFolders: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier.fillMaxSize()) {
        when {
            access != Access.ALLOWED -> Asking(access, onAllow)
            all == null -> Note("Finding your music...")
            all.isEmpty() -> Note("No music found on this phone.")
            here.isEmpty() ->
                Column(Modifier.padding(top = 12.dp)) {
                    Note("There's no music in the folders you chose.")
                    PaperButton("Choose folders", onFolders, Modifier.padding(20.dp, 8.dp))
                }
            else -> {
                Row(Modifier.padding(start = 16.dp, top = 12.dp, end = 12.dp, bottom = 12.dp), Arrangement.spacedBy(4.dp), Alignment.CenterVertically) {
                    val keyboard = LocalSoftwareKeyboardController.current
                    PaperField(
                        search,
                        onSearch,
                        "Search your songs",
                        Modifier.weight(1f).padding(end = 4.dp),
                        PaperRes.drawable.ic_search,
                        { onSearch("") },
                        KeyboardOptions(imeAction = ImeAction.Search),
                        KeyboardActions { keyboard?.hide() },
                    )
                    Pebble(Res.drawable.ic_shuffle, "Shuffle", { onShuffle(!shuffle) }, on = shuffle)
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
        Pebble(Res.drawable.ic_sort, "Sort", { open = true }, state = "By ${order.label.lowercase()}")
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

/**
 * The songs, starting near the current one. A new [arrangement] starts again at the top. [onNearEnd] is called once
 * the last 5 songs are in sight, once for each length of the list; [end] comes after the songs.
 */
@Composable
private fun Songs(
    songs: List<Song>,
    current: Int?,
    onSong: (Int) -> Unit,
    arrangement: Any? = null,
    onNearEnd: (() -> Unit)? = null,
    end: @Composable () -> Unit = {},
) {
    val start = rememberSaveable(arrangement, saver = LazyListState.Saver) {
        LazyListState(((current ?: 0) - 2).coerceAtLeast(0))
    }
    if (onNearEnd != null) {
        val near by remember(songs.size) {
            derivedStateOf { (start.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0) >= songs.size - 5 }
        }
        LaunchedEffect(songs.size, near) { if (near) onNearEnd() }
    }
    LazyColumn(state = start, contentPadding = PaddingValues(8.dp, 0.dp, 8.dp, 8.dp)) {
        itemsIndexed(songs) { index, song -> SongRow(song, index == current) { onSong(index) } }
        item { end() }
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

/** A page's own heading, in the middle as on the computer apps' pages: Back on its left, and on its right [end], or
 * room as wide as Back so that the middle is the page's. */
@Composable
fun PageHeading(title: String, backName: String, onBack: () -> Unit, end: @Composable () -> Unit = { Spacer(Modifier.minimumInteractiveComponentSize().size(LocalPaper.current.pebble)) }) {
    Row(Modifier.fillMaxWidth().padding(12.dp, 8.dp), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
        Pebble(PaperRes.drawable.ic_arrow_left, backName, onBack)
        Text(
            title,
            Modifier.weight(1f).semantics { heading() },
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            textAlign = TextAlign.Center,
            style = LocalPaper.current.title,
        )
        end()
    }
}

@Composable
internal fun Note(text: String) = Text(text, Modifier.padding(20.dp, 8.dp), color = LocalPaper.current.muted, style = LocalPaper.current.body)

@Composable
internal fun Problem(text: String) =
    Text(text, Modifier.padding(20.dp, 0.dp, 20.dp, 12.dp), color = MaterialTheme.colorScheme.error, style = LocalPaper.current.body)
