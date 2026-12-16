// SPDX-License-Identifier: AGPL-3.0-or-later
package app.homeplay

import app.homeplay.resources.ic_down
import app.homeplay.resources.ic_heart
import app.homeplay.resources.ic_next
import app.homeplay.resources.ic_pause
import app.homeplay.resources.ic_play
import app.homeplay.resources.ic_previous
import app.homeplay.resources.ic_repeat
import app.homeplay.resources.ic_repeat_one
import app.homeplay.resources.ic_shuffle
import app.homeplay.resources.Res
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.home.paper.LineSlider
import app.home.paper.LocalPaper
import app.home.paper.PaperButton
import app.home.paper.PaperSlider
import app.home.paper.Pebble
import app.home.paper.paperSheet

fun clock(ms: Long): String {
    val s = ms / 1000
    fun two(n: Long) = n.toString().padStart(2, '0')
    return if (s < 3600) "${s / 60}:${two(s % 60)}" else "${s / 3600}:${two(s / 60 % 60)}:${two(s % 60)}"
}

/** What is playing, under every screen. Tapping it opens the full player. */
@Composable
fun PlayerBar(
    now: Now,
    progress: Progress,
    onOpen: () -> Unit,
    onPlayPause: () -> Unit,
    onNext: () -> Unit,
    onSeek: (Long) -> Unit,
    modifier: Modifier = Modifier,
) {
    val look = LocalPaper.current
    var slid by remember(now.queue, now.index) { mutableStateOf<Float?>(null) }
    val length = progress.lengthMs
    val part = slid ?: if (length > 0) progress.positionMs.toFloat() / length else 0f
    val times = "${clock((part * length).toLong())} of ${clock(length)}"
    Column(modifier.padding(8.dp).fillMaxWidth().paperSheet().clickable(onClickLabel = "Open the player", onClick = onOpen).padding(8.dp, 8.dp, 8.dp, 0.dp)) {
        Row(Modifier, Arrangement.spacedBy(4.dp), Alignment.CenterVertically) {
            Cover(now.song.cover, 44.dp, look.rowRadius)
            Column(Modifier.weight(1f).padding(horizontal = 6.dp)) {
                Text(now.song.title, maxLines = 1, overflow = TextOverflow.Ellipsis, style = look.ui)
                if (slid != null) Text(times, color = look.muted, maxLines = 1, style = look.small.copy(fontFeatureSettings = "tnum")) else ArtistOrProblem(now, look.small)
            }
            PlayPause(now, onPlayPause)
            Pebble(Res.drawable.ic_next, "Next", onNext)
        }
        LineSlider(
            part,
            { slid = it },
            { onSeek((it * length).toLong()) },
            "Position in the song",
            Modifier.fillMaxWidth().padding(horizontal = 4.dp),
            enabled = length > 0,
            state = times,
        )
    }
}

/** Everything about what is playing: [next] are the songs to come, with their places in the queue. */
@Composable
fun FullPlayer(
    now: Now,
    progress: Progress,
    next: List<Pair<Int, Song>>,
    onClose: () -> Unit,
    onSeek: (Long) -> Unit,
    onPrevious: () -> Unit,
    onPlayPause: () -> Unit,
    onNext: () -> Unit,
    onShuffle: (Boolean) -> Unit,
    onRepeat: () -> Unit,
    onSong: (Int) -> Unit,
    radio: RadioState? = null,
    radioMessage: String? = null,
    onRadio: () -> Unit = {},
    saved: Boolean? = null,
    onSave: () -> Unit = {},
    liked: Boolean? = null,
    onLike: () -> Unit = {},
    modifier: Modifier = Modifier,
) {
    val look = LocalPaper.current
    BoxWithConstraints(modifier.fillMaxSize(), Alignment.TopCenter) {
        // A phone on its side: the cover beside the rest, so that the buttons are still on the screen
        val wide = maxWidth > maxHeight
        val cover = if (wide) minOf(maxHeight - 88.dp, maxWidth * 0.4f) else minOf(maxWidth - 64.dp, maxHeight * 0.44f, 420.dp)
        val picture = @Composable { Cover(now.song.cover, cover, look.barRadius, Modifier.padding(top = 8.dp).paperSheet()) }
        val rest =
            @Composable { place: Modifier ->
                Column(place.padding(24.dp, if (wide) 4.dp else 20.dp, 24.dp, 0.dp)) {
                    // The song, and its heart beside it (only a song from the web can be liked)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(now.song.title, Modifier.semantics { heading() }, maxLines = 2, overflow = TextOverflow.Ellipsis, style = look.title)
                            ArtistOrProblem(now, look.body)
                            if (now.failed && now.problem != null) {
                                Text("Why: ${now.problem}", color = MaterialTheme.colorScheme.error, maxLines = 3, overflow = TextOverflow.Ellipsis, style = look.small)
                            }
                        }
                        if (liked != null) Pebble(Res.drawable.ic_heart, "Like", onLike, on = liked, state = if (liked) "Liked" else "Not liked")
                    }
                    SeekBar(now, progress, onSeek, Modifier.padding(top = 8.dp))
                    Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), Arrangement.SpaceBetween, Alignment.CenterVertically) {
                        Pebble(Res.drawable.ic_shuffle, "Shuffle", { onShuffle(!now.shuffle) }, on = now.shuffle)
                        Pebble(Res.drawable.ic_previous, "Previous", onPrevious, size = 52.dp)
                        PlayPause(now, onPlayPause, 68)
                        Pebble(Res.drawable.ic_next, "Next", onNext, size = 52.dp)
                        RepeatControl(now.repeat, onRepeat)
                    }
                    RadioControl(radio, onRadio)
                    radioMessage?.let { Text(it, Modifier.fillMaxWidth().padding(top = 4.dp), color = MaterialTheme.colorScheme.error, textAlign = TextAlign.Center, style = look.small) }
                }
            }
        LazyColumn(Modifier.widthIn(max = if (wide) 900.dp else 560.dp).fillMaxWidth().fillMaxHeight(), contentPadding = PaddingValues(bottom = 16.dp)) {
            item {
                Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                    Row(Modifier.fillMaxWidth().padding(12.dp, 8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Pebble(Res.drawable.ic_down, "Close the player", onClose)
                        Text(now.queueName, Modifier.weight(1f).padding(horizontal = 8.dp), color = look.muted, textAlign = TextAlign.Center,
                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                        // What is playing kept in Playlists; otherwise a space as wide, so the name is in the middle
                        if (saved != null) {
                            SaveControl(saved, onSave)
                        } else {
                            Spacer(Modifier.width(48.dp))
                        }
                    }
                    if (wide) {
                        Row(Modifier.padding(start = 24.dp), verticalAlignment = Alignment.CenterVertically) {
                            picture()
                            rest(Modifier.weight(1f))
                        }
                    } else {
                        picture()
                        rest(Modifier.fillMaxWidth())
                    }
                }
            }
            if (next.isNotEmpty()) {
                item {
                    Text("Up next", Modifier.padding(24.dp, 16.dp, 24.dp, 6.dp).semantics { heading() }, color = look.muted, style = look.ui)
                }
                items(next) { (index, song) -> Box(Modifier.padding(horizontal = 16.dp)) { SongRow(song, false) { onSong(index) } } }
            }
        }
    }
}

/** Radio for a song: a word, in the middle under the controls. */
@Composable
private fun RadioControl(radio: RadioState?, onRadio: () -> Unit) {
    if (radio == null) return
    Box(Modifier.fillMaxWidth().padding(top = 4.dp), Alignment.Center) {
        when (radio) {
            RadioState.RADIO -> PaperButton("Radio", onRadio)
            RadioState.STARTING -> PaperButton("Starting radio", {}, enabled = false)
        }
    }
}

@Composable
private fun PlayPause(now: Now, onPlayPause: () -> Unit, size: Int = 40) =
    Pebble(if (now.playing) Res.drawable.ic_pause else Res.drawable.ic_play, if (now.playing) "Pause" else "Play", onPlayPause, size = size.dp, primary = true)

@Composable
private fun RepeatControl(mode: Repeat, onRepeat: () -> Unit) {
    val (icon, state) =
        when (mode) {
            Repeat.ONE -> Res.drawable.ic_repeat_one to "This song"
            Repeat.ALL -> Res.drawable.ic_repeat to "All songs"
            else -> Res.drawable.ic_repeat to "Off"
        }
    Pebble(icon, "Repeat", onRepeat, on = mode != Repeat.OFF, state = state)
}

@Composable
private fun ArtistOrProblem(now: Now, style: TextStyle) {
    val platform = WebSources.of(now.song.address)?.name
    val text =
        when {
            !now.failed -> now.song.artist
            platform != null -> "Stopped: $platform isn't sending the songs"
            else -> "Stopped: the song can't be played"
        }
    if (text.isEmpty()) return
    val color = if (now.failed) MaterialTheme.colorScheme.error else LocalPaper.current.muted
    Text(text, color = color, maxLines = 1, overflow = TextOverflow.Ellipsis, style = style)
}

/** Follows the song. While it is dragged it follows the finger, and the song jumps there on release. */
@Composable
private fun SeekBar(now: Now, progress: Progress, onSeek: (Long) -> Unit, modifier: Modifier) {
    val look = LocalPaper.current
    var dragged by remember(now.queue, now.index) { mutableStateOf<Float?>(null) }
    val length = progress.lengthMs
    val position = dragged?.toLong() ?: progress.positionMs.coerceIn(0, length)
    val times = look.tiny.copy(color = look.muted, fontFeatureSettings = "tnum")
    Column(modifier) {
        PaperSlider(
            position.toFloat(),
            { dragged = it },
            {
                dragged?.let { onSeek(it.toLong()) }
                dragged = null
            },
            0f..length.coerceAtLeast(1).toFloat(),
            "Position in the song",
            enabled = length > 0,
            state = "${clock(position)} of ${clock(length)}",
        )
        Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween) {
            Text(clock(position), style = times)
            Text(if (length > 0) clock(length) else "-:--", style = times)
        }
    }
}
