# HomePlay: song search, song radio and saved Mixes

Status: built and merged (PR #53), checked on the owner's phone (2026-12-16). Short design (a small feature). Requirements PLAY-12, PLAY-13, PLAY-14.

## Why

The owner wants to find a song in HomePlay, play it, and keep going with more like it, without going to YouTube: "search
a song, and then from within homeplay press radio to create and play the mix and then save the radio as a playlist".
The radio is only YouTube's own Mixes (the owner: "YouTube mix radio only"); nothing for the phone's songs.

## Goals

- **Search** YouTube Music for songs (songs only: no videos, albums or artists) from the Playlists page. A result
  tapped plays that song on its own. Nothing about a search is kept.
- **Radio** in the full player, only while a web song plays: the queue becomes that song's Mix. The song keeps
  playing; the Mix's songs follow in Up next. The bar and the full player name it "<song> radio".
- While a Mix plays, that place says **Save**: the Mix is added to Playlists under YouTube's name for it. Once it is
  in Playlists it says **Saved** and does nothing.
- **Pasted Mix links** (YouTube or YouTube Music, `list=RD…`) are saved like any playlist, under YouTube's name, e.g.
  "Mix – First song".
- A Mix never ends: it is read a page at a time (about 25 songs). The open playlist shows the first page and reads more
  as it is scrolled near its end; the player reads more when 5 songs or fewer are left, with the screen off too. A
  radio and a saved Mix never run dry.
- If YouTube doesn't answer, it says so in words where it happens (a search, starting a radio, saving, the open
  playlist), and the player plays what it has, trying again at the next song.

## Variety (added after the owner's check, 2026-12-16)

The owner: "the radio doesn't have enough variety for me, it selected all songs from the same artist... more like
discover style within the same song style". YouTube's Mixes lean on the song's own artist (for one well-known rapper,
22 of 43 songs), whether from YouTube Music or YouTube, and its own Discover setting isn't readable. So HomePlay does
both of these (the owner: "3 sounds perfect"):

- **Spread**: no artist more than 3 times in any 6 songs in a row (the owner first chose 1 in 5, then "Change it to
  3/6 same artist"); extras are dropped. If that would drop everything
  read, the first new song is kept, so the radio never stalls. Songs with no artist are never held back.
- **Wander**: more is read from the Mix of the latest song by an artist other than the first song's (the last song if
  there is none), not from the same Mix, so the radio drifts through related artists in the same style. It prefers
  songs heard to their end, and never a song skipped before its end (the owner: "if a song is skipped before it ends
  not to run the new mix off of that one even if it is a different artist"); the playback service keeps both, as it
  sees every skip (notification and earbuds too). A saved
  radio still starts from its own Mix each time it is opened.

## Non-goals

A radio from a phone song (it would need matching phone songs to YouTube); another platform's search or radio; videos,
albums or artists in search; search history; adding a found song to a playlist; saving which songs a Mix had (only its
link is kept, and YouTube builds a Mix anew, so a saved Mix may differ each open); any change to how ordinary playlists
are read (all their songs, fresh on every open, PLAY-2).

## Failure even if it "works"

The music stops at the end of a Mix's first page (above all with the screen off); the Playlists page or the full player
gets crowded; the screens or the player learn YouTube's name or what a Mix is.

## Approaches

1. **Search, a radio link and an endless reading in the `WebSource`, used by all.** A radio and a saved Mix are the
   same thing: a Mix link. The source says whether a playlist is endless, and gives the songs after a given song; the
   playback service asks near the queue's end, the open playlist near the list's end. Ordinary playlists keep their
   one full reading. **Chosen.**
2. A fixed 50 songs from a Mix, then stop. Simplest, but runs dry, against the point of a radio. Not chosen.
3. Mixes as their own kind on the Playlists page, or search as a third page in the top bar. More on screens meant to
   stay minimal. Not chosen.

## Decided

- Search shares the Playlists page's one field: "Paste a playlist link or search for a song". Its button says Add for
  a link and Search for anything else. Results replace the list of playlists until the field is cleared.
  (Claude's call, to keep one field and no new page.)
- Radio/Save is a control in the full player, as visible text.
- Starting a radio replaces the queue without stopping the song, as playing anything replaces it; nothing about a
  radio is kept unless saved.
- More of a Mix is read from its last song (the Mix's songs after that song), so the service needs nothing kept
  between pages, and a reopened app goes on as before. Songs already in the queue are dropped from what is read; a
  reading that adds nothing new is the end.
- Shuffle works on the songs read so far. Repeat all only comes into play if more can't be read.
- Everything about YouTube lives in its `WebSource` (NewPipeExtractor already reads Mixes and searches YouTube Music);
  the screens, the saved list and the player name no platform (ADR 0037's rule). ADR 0037 and HomePlay's
  requirements change with this: searching YouTube is no longer "not planned".

## Left to the builder

The exact look and place of Radio/Save; the words of messages.
