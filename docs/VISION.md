# Vision

## Why

Three personal apps (homepix, homedocs, homeview) were built separately: two as PySide6 desktop apps and one as
an Electron app with its own server. None is in production and nobody else uses them, so they can be rebuilt
from scratch, and each may be unusable while that happens.

## Where this is going (the owner's goals)

1. **One personal design language across all three apps.** Textured surfaces, real-world, natural-feeling
   buttons and interactions: controls that press in and spring back, soft layered shadows, subtle grain or
   material textures, a consistent light direction. Nothing flat or generic.
2. **Each app becomes a local server** on the home machine, reached from any of the owner's devices, at home
   or away, over **Tailscale**, and never exposed to the public internet.

(Written as the owner's own setup; since ADR 0010 the same holds for anyone who installs an app.)

HomePlay (2026-12-14) is the exception to the second goal: a music player that is only an Android app, with no server
and, for now, no Tailscale (ADR 0037). It shares the design language.

## What "done" looks like

**The platform**
- Three apps that feel like one family but are absolutely separate to the user: three addresses, three icons,
  no shared login, and any one can be installed without the others.
- The design system exists once (tokens, textures, components) and every app uses it; a style page shows
  every component in every state.
- Every app is served on the tailnet over HTTPS with a MagicDNS name, and opens on the owner's phone and
  laptop, at home and away, with nothing open to the internet.
- A cold session can read the docs and carry on.

**homepix**: everything the desktop app does that still makes sense in a browser (see its requirements):
timeline, folders, people and "Who is this?", search by description, duplicates, organizing, metadata edits,
import automations, with every file change journaled and undoable. The phone story is still to be decided.

**homedocs**: ask a question from any device and get a short answer built only from the owner's documents,
each sentence linked to its source, at least as accurate as homedocs 0.13 on its eval.

**homeview**: watch and listen to the home camera live from any device, with pan and tilt and the loud-sound
alert, through the tailnet only. Recording and motion detection only after looking at Frigate.

**homeplay**: the music on the phone and web playlists (YouTube Music first) in one very clean, minimal player that
goes on with the screen off.

## Who it's for

Anyone: lots of people on their own machines (ADR 0010). Each person installs only the apps they want, on a
computer at home, and reaches them from their own devices over their own tailnet. Setup has to work for
someone who isn't technical.

## Not the goal

- Public hosting or a service we run; every install is on its owner's own machine.
- Exposing anything to the public internet, even "just the login page".
