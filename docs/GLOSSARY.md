# Glossary

One name per thing, used in the UI, the code and the docs. Words carried over from the old apps keep their
meaning there unless noted.

## Platform

| Term | Meaning |
|---|---|
| **app** | One of homepix, homedocs, homeview: its server, web UI and tray icon, as one download; or homeplay, a phone app on its own (Android and iPhone) |
| **home machine** | The computer an app runs on |
| **install** | One app installed on one computer, with its own library, shared by everyone who can reach it |
| **household** | The people who can reach an install, through the tailnet or a shared machine |
| **tailnet** | A Tailscale network; the only way to reach an app from another device (its own computer uses `localhost`) |
| **design system** | `packages/design`: tokens, textures, components |
| **paper controls** | The design system's controls as native Android ones (`apps/phone-shell/android`), drawn from the same tokens |
| **setup** | A fresh install's first screens on its computer, before the app: Auto start, Tailscale, then the app's own step (HomePix's folders, HomeDocs' first run, HomeView's camera); shown until finished, never to a tailnet visitor |
| **token** | One named design value (a colour, a shadow, a press depth, a spring) in the JSON source |

## homepix

| Term | Meaning |
|---|---|
| **library** | Everything homepix knows: the library folders and the database about them |
| **library folder** | A folder the owner added to the library; may be on a removable drive (then **offline** when unplugged) |
| **left out** | A folder inside a library folder that the owner chose to leave out (Settings): its photos are hidden and no longer read, nothing on disk is touched; Bring back shows them again. The old homepix called these "excluded" |
| **photo** | One photo or video in the library, a row in `photos`. "Photo" covers videos unless a sentence says otherwise |
| **index**, **indexing** | Reading library folders into the database: dates, thumbnails, search vectors, faces. Never changes a file |
| **fingerprint** | A file's quick content hash (size plus first and last 64 KB; `qhash` in the code). Photos are tracked by it, not by path |
| **timeline** | Every photo by date, newest first, grouped by month |
| **search reading** | What a photo looks like to the search model: 512 numbers, read from its 256 px thumbnail (`search_vectors` in the index). A search's words get one too, and the closest photos match |
| **face** | One detected face in a photo, with its box and face print |
| **person** | A named person; faces are assigned to people |
| **group** | Unnamed look-alike faces shown together in "Who is this?" (homepix's word; use it rather than "face cluster") |
| **operation** | One journaled change to files or people (a move, a rename, a naming), undoable and recoverable after a crash |
| **import** (import automation) | A rule that brings new files from its **Comes from** folder (one another app fills, or a phone's) into its **Goes into** folder in the library, by itself (`rules` in the old code; `imports` in the index). Set up in Settings |
| **paired phone** | A phone allowed to send photos: its tailnet login and device plus a token from pairing (`phones` in the index). Only it can send, only into its **phone folder** |
| **pairing code** | The one-time code in Use on your phone's QR (good once, for 10 minutes) that the HomePix app sends back to pair |
| **the core** | The phone app's shared Go part (`apps/homepix/phone/core`): Tailscale, the page's way in, pairing, sending, Share's fetch |
| **phone folder** | The folder homepix keeps for a paired phone (`<data dir>/phones/<id>/`): its import's Comes from |
| **Comes from**, **Goes into** | An import's two folders. Called "Import from" and "Import to" in the old app. The page doesn't show these words: it asks "Which folder do new photos arrive in?" and "Where should they go?" |
| **portable copy** | `.homepix/portable.db` inside a library folder, which carries what's known about its photos to another computer (ADR 0033). The old homepix kept its own in `.homepix/library.db`, which is only read |
| **Declutter**, **clutter** | The page of photos that may be junk (ads and flyers, screenshots, documents and receipts, memes, accidental shots), in **sections** by kind. A photo **kept** there isn't listed again; Undo takes a Keep back |
| **duplicates** | Copies of one photo: the same file (exact) or the same picture saved again smaller or in another format (near). A **group** of them has one **keeper**, the copy kept, marked "Keep"; the others are **extras**, which Move all sends to the Trash |

There are no **collections** or albums: homepix uses real folders only (virtual albums are not planned).

## homedocs

| Term | Meaning |
|---|---|
| **folder** | A folder the owner chose to be searched; its subfolders are included |
| **file** | One document in a folder (PDF, Word, Markdown, text) |
| **passage** | About 100 words of a file, with its file, pages and headings; the unit of search |
| **quote** | The answer of record: the documents' own words that answer a question, with their file and page |
| **piece** | One quote: the marked words (the phrase), the sentence they're in, and its context (a sentence either side) |
| **marker** | The model that reads a question with a passage and marks the words that answer it |
| **sureness** | The marker's score for a mark, 0 to 1: 0.8 or more is "the answer", 0.35 to 0.8 "this may answer it" |
| **closest** | The passages shown with "your documents don't say": the nearest the documents come |
| **expanded words** | Search by a learned sparse model's words for each passage (sparse search); off by default |
| **written answer** | The reply the chat model writes after the quotes, from them only, labelled "In short" |
| **part** | One of the separate questions in a question that asks several; each is searched and quoted |
| **tell me about list** | For "tell me about …": what the documents say about a subject, grouped by document, with a summary above |
| **conversation** | The questions asked on the Ask page since it opened or since "New conversation"; follow-ups use it |
| **chat model** | The small model that splits questions and writes the written answer, run by llama-server (ADR 0034) |
| **source** | The quote behind one sentence of a written answer |
| **eval** | The question set and scoring that every change to search or answering is measured with |
| **bake-off** | The eval's runs that chose homedocs' models and settings (`docs/apps/homedocs/BAKEOFF.md`) |

## homeview

| Term | Meaning |
|---|---|
| **camera** | One camera homeview shows |
| **live view** | The camera's picture and sound as they happen |
| **clip** | A recorded stretch of video. Reserved: homeview records nothing yet |
| **camera reader** | go2rtc, which HomeView runs to read the camera and stream it (ADR 0035); said so on the page |
| **joystick** | The control at the picture's bottom right that pans and tilts a camera while it's held |
| **Full** | The viewer filling the screen |
| **Change camera** | Settings' way to set up a camera in place of the one in use |

## homeplay

| Term | Meaning |
|---|---|
| **playlist** | A web playlist saved by its link; its songs are read from the platform each time it's opened |
| **phone songs** | The music already on the phone, on the Songs page: all of it, or only that in the chosen folders |
| **music folders** | The page (☰ → Music folders) where the phone's folders to play from are chosen |
| **web source** | A platform whose playlists HomePlay can play and whose songs it can search (`WebSource`); YouTube is the only one |
| **radio** | A song's Mix played after it, from the full player's Radio; the save icon keeps it in Playlists |
| **liked songs** | Songs kept with the full player's heart, newest first; the first row of Playlists, played as a playlist |
| **Mix** | YouTube's playlist of songs like one song, which never ends; HomePlay reads it a page at a time |
| **queue** | What the player is playing, in order: a playlist, or the phone songs as they were listed when one was tapped |
| **player bar** | The strip under every page with what's playing; its line can be slid to seek, a tap opens the **full player** |
| **up next** | The songs to come, in the order they will play (shuffled, if shuffle is on) |
| **shared code** | `apps/homeplay/phone/shared`: what HomePlay is on both phones (screens, rules, YouTube Music), Kotlin Multiplatform |
| **paper** | The design system's material for native screens (sheets, shadows, grain, controls), `apps/phone-shell/paper` |
