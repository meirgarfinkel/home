# HomePlay requirements

A very clean, minimal music player for Android (ADR 0037; design `docs/superpowers/specs/2026-12-14-homeplay-design.md`).

| | What | State |
|---|---|---|
| PLAY-1 | Save web playlists by link (YouTube and YouTube Music, public or unlisted); open, play, remove; rename and move (one dialog: a name, a place in the list by arrows or a typed number) | built |
| PLAY-2 | A playlist's songs read fresh on every open, all of them, the current one marked | built |
| PLAY-3 | The songs on the phone: listed, searched by title, artist or album, sorted by any of them | built |
| PLAY-4 | Music goes on with the screen off or another app open; pauses for calls and unplugged earbuds | built |
| PLAY-5 | Notification, lock screen and earbuds: previous, play/pause, next; a tap on the notification opens HomePlay | built |
| PLAY-6 | Shuffle that plays every song once from the current one; repeat all or one | built |
| PLAY-7 | The player bar, its line slid to seek; the full player: cover, seek bar, every control, up next; a swipe down closes it | built |
| PLAY-8 | A song that fails is retried once, then skipped; after 5 in a row it stops and says so | built |
| PLAY-11 | The folders the phone's songs come from: all music, or the folders chosen (☰ → Music folders), each with those inside it | built |
| PLAY-12 | One search field on the Playlists page (no button): words find songs, a song found plays on its own; a playlist link opens and plays it, not yet saved | built |
| PLAY-13 | Radio in the full player: any web song's Mix plays after it, from inside a radio too. A save icon (in the full player's top corner and on a playlist's page) keeps what plays in Playlists, or takes it off | built |
| PLAY-14 | Mix links saved as playlists; a Mix is read a page at a time and never runs dry, with the screen off too | built |
| PLAY-15 | HomePlay on iPhone: Playlists, search, radio and saved Mixes, the lock screen's controls, playing with the screen off (no Songs page) | built, unchecked on an iPhone |
| PLAY-16 | Liked songs: the heart beside the song's name in the full player keeps a web song, newest first; they play as the first playlist | built |
| PLAY-9 | Another web platform beside YouTube | later, if wanted |
| PLAY-10 | Music from one's own computer over Tailscale | undecided |

Not planned: downloading from the web platforms, accounts and private playlists, searching for videos, albums or artists, a radio from a phone song, lyrics, an
equalizer, making playlists of phone songs, an iPhone app.
