# Design system

The one design language shared by homepix, homedocs, homeview and homeplay. Worked out with the owner on 2026-11-27
in browser mockups (kept in `.superpowers/brainstorm/`, not committed). The token source will be one JSON file
in `packages/design` (ADR 0006). Built in phase 1: `packages/design/tokens/*.json` holds these values and
generates `dist/tokens.css`; every component below is built and shown in every state on the style page
(`pnpm --filter @home/design dev`). CSS variables are kebab-case (`color.accent.onFill` →
`--ds-color-accent-on-fill`).

## Principles (the owner's words)

- Textured surfaces, real-world, natural-feeling buttons and interactions.
- Controls that press in and spring back.
- Soft layered shadows.
- Subtle grain or material textures.
- A consistent light direction.
- Nothing flat or generic.

## Material: paper

The apps are made of **paper**: flat sheets of cool grey card stock laid on top of each other, with a fine
grain and faint fibres. Chosen over "Instrument" (brushed metal, hard keys) and "Clay" (soft rubber); from
Clay the owner kept the round back button, which became the pebble (below).

- **Light comes from the top left,** always. Shadows fall down and to the right; lit edges are on top.
- **Layers are sheets.** Each layer up casts a longer, softer shadow and, at night, is a step lighter.
- **Texture is pre-rendered, never a live filter.** The web page is anodized aluminium: a flat colour and a
  fine grey grain, one tiled image (below); the phone apps' page has a fine grain and long fibres; every control (buttons, pebbles) also carries its own fine grain, a small
  tiled image on its face. The owner noticed that warmth reads as texture; texture gives that feeling while
  the colour stays clean. Rejected for controls: a dish in the middle (darker centre), the inverted dish
  (lighter centre), a dish with grain, and a stringier fibre.
- **Photo grids have no styling** (ADR 0008): tiles are plain images in plain cells, with no shadow, texture,
  border, rounded corner, filter or press animation. Only the selection mark and a video's length are drawn
  over a tile, as simply as possible. The paper is the chrome around the grid.

### Layers

| Layer | What sits on it | Day | Night |
|---|---|---|---|
| 0 page | the photo grid, the phone apps' page | `#e9ebed` (was `#e6e8ea`; owner: "a tiny bit lighter") | `#1b1c21` (was `#0e0f11`, too dark; a cool blue-grey chosen over `#1b1d20`, which read slightly green) |
| page | the web page's own background, under everything (`color.page`, with `texture.page`, below) | `#dadbdd` | `#1f2124` |
| 1 bar | toolbars, sidebars, panels; on the web page the bar on top and the cards (Settings, Use on your phone, …) and the ☰ menu (on layer 2; its row under the finger stays solid) are 40% opaque (`sheet.opacity`; the owner tried 85%, 50% and 90%, and chose 40%), and blur what is behind them by 14 px (`sheet.blur`; the owner: see-through, but not distracting), so the aluminium shows faintly through them | `#f3f4f5` | `#2a2c30` |
| 2 control | buttons, menus, pebbles | `#f5f6f7` | `#3a3d42` |
| 3 dialog | dialogs, the chosen menu row | `#f8f9fa` | `#464a50` |
| 4 control on a dialog | buttons inside a dialog | `#ffffff` | `#555960` |
| well | fields, the segmented control's track, a switch's track: cut into the paper | `#dcdfe2` | `#0b0c0e` |

**Night** separates layers by contrast, not by lifting everything: a near-black page, clean neutral cool
greys, each step clearly lighter, and on every sheet a fine lit top edge, a thin dark outline and a deep
shadow. Because shadows barely show on a near-black page, night controls are raised with light instead: a
brighter lit top edge (white at 24% on controls) and each control's face lit softly from above (a gradient
from white at 7% at the top to nothing at 60% down; pebbles at 160°, 8%). Rejected after four rounds: bigger
steps up (washed out and faded), warm browns (muddy), cream day; and later, lighter controls and a light rim
outside each control.

## Tokens (starting values)

### Colour

| Token | Day | Night | Use |
|---|---|---|---|
| `ink` | `#1f2226` | `#eef0f2` | text |
| `muted` | `#5a6067` | `#babfc4` | secondary text, placeholders |
| `accent.fill` | `#ad552b` | `#ad552b` | primary buttons, switches that are on |
| `accent.onFill` | `#fff7ee` | `#fff3e8` | text on an accent fill |
| `accent.text` | `#9c4824` | `#efb08c` | accent as text: links, source numbers |
| `focus` | `#3a7fc2` | `#8cc2f0` | the focus ring |
| `edge.light` | white at 95% | white at 13% | the lit top edge of a sheet |
| `edge.dark` | none | black at 85% | the outline around a sheet at night |
| `shadow` | `rgba(20,30,40,.18)` | black at 70% | near, small shadows |
| `shadowDeep` | `rgba(20,30,40,.28)` | black at 95% | far, soft shadows; pressed inner shadow |

One accent for all three apps (terracotta), for the strongest family look; the app's name and icon say which
app it is. Rejected: an accent per app.

The accent is split in three so every use passes contrast (see Accessibility). These are my adjustments of the
`#b4592d` shown in the mockups, too small to see: white text on `#b4592d` was 4.4:1, under the 4.5:1 minimum;
`#b4592d` as small text was 3.9:1 by day and 2.9:1 on the night bar. Night `muted` likewise went from
`#a3a8ae` (3.7:1 on a dialog) to `#babfc4` (4.8:1), day `muted` from `#5f656c` (4.4:1 in a well, where
placeholders sit) to `#5a6067` (4.75:1), and night `accent.text` to `#efb08c` (4.8:1 on a dialog).
`muted` and `accent.text` are never used on layer 4 (controls on a dialog), where they'd fall short.

### Type

Inter for everything, bundled with each app, never loaded from the internet. Legibility comes first for the
owner. Rejected: Plus Jakarta Sans, Figtree, a Newsreader serif for titles.

| Token | Size / weight | Use |
|---|---|---|
| `type.title` | 22 px / 650 | a page or answer title |
| `type.body` | 15 px / 400, line height 1.5 | reading text (an answer, a description) |
| `type.ui` | 14 px / 500 | controls, labels, menus |
| `type.small` | 13 px / 500 | secondary lines |
| `type.tiny` | 12 px / 500 | status lines, captions |
| | tabular figures | any number that changes or lines up (counts, dates, times) |

### Shape and spacing

- Corners: text button 11 px, field and segmented control 12 px, menu 14 px, bar 16 px, dialog 18 px, menu row
  9 px, checkbox 5 px, pebble round, tracks (switch, slider, progress) as pills (999 px).
- Pebble: 40 px across (touch target, see Accessibility).
- Spacing on a 2 px base: 2, 4, 6, 8, 10, 12, 16, 24, 32.
- Every app's page is laid out by the same classes in `base.css`: `ds-page` (at most 1600 px wide, 12 px above
  the bar, 16 px at the sides, 10 px on touch screens, 16 px under the bar), `ds-column` (what's read or filled
  in: 52 rem, in the middle), `ds-card` (16 px by 24 px inside) and `ds-qr` (black on white, at night too).
  The bar on top is as wide as that column on every page, also above the library and the camera's picture. Settings
  is one card (`ds-settings`), the cards in it (a folder, an import, the camera) pressed in as wells
  (`ds-group`). Its Theme, Auto start and Updates sections are shared components.
  Use on your phone ends the same in each app (`WithoutApp`): "For use without the app", with the address.
  Photos and the camera's picture use the page's whole width; on phones they run edge to edge.

### Shadows (elevation)

Each is a stack: a lit top edge, then a near shadow and a far one. At night `edge.dark` is added as a 1 px
outline to every raised sheet.

| Token | Value (day; night uses the night colours) |
|---|---|
| `elevation.control` | `inset 0 1px 0 edge.light`, `0 1px 1px shadow`, `0 3px 6px -2px shadow` |
| `elevation.bar` | `inset 0 1px 0 edge.light`, `0 1px 2px shadow`, `0 6px 14px -8px shadowDeep` |
| `elevation.menu` | `inset 0 1px 0 edge.light`, `0 2px 4px shadow`, `0 14px 28px -10px shadowDeep` |
| `elevation.dialog` | `inset 0 1px 0 edge.light`, `0 3px 6px shadow`, `0 24px 44px -14px shadowDeep` |
| `elevation.pebble` | `-3px -3px 7px edge.light`, `3px 4px 9px -2px shadowDeep` |
| `light.face` (night) | on every control: `inset 0 1px 0` white at 24%, and `linear-gradient(white 7%, transparent 60%)` on the face |
| `elevation.well` | `inset 0 1px 2px shadow`, `0 1px 0 edge.light` |
| `elevation.pressed` | `inset 0 1px 0 rgba(0,0,0,.28)`, `inset 0 0 0 1px rgba(0,0,0,.10)`, `inset 2px 2px 3px shadowDeep` |
| `elevation.thumb` | switch and slider thumbs: `0 1px 1px shadow`, `0 2px 5px -1px shadowDeep`; no white light and no lit face, in either theme (owner: remove the glare and white shadow). Their tracks carry the night lit edge (`light.sunkEdge`), chosen later |
| `elevation.track` | the slider track: `inset 0 1px 2px shadow`, without the well's white lip |
| `elevation.field` | text and search fields, the segmented control's well: a little deeper than `elevation.well` (`inset 0 1px 1px shadow`, `inset 0 2px 5px -1px shadowDeep`, `0 1px 0 edge.light`) |
| sunk controls | a switch's track and a checkbox's box always carry `elevation.pressed`, on or off, so they look like a pressed button (owner: "darker shadow and deeper into the page") |
| `light.sunkEdge` | added to every sunk part (switch track, checkbox, fields, segmented well, slider and progress tracks). Night: the lower edge catches the light, `inset 0 -1px 0` white 32% and `0 1px 0` white 16%; day: nothing. Light comes from above, so a recess's lower inside edge is lit; by night a black shadow vanishes on the near-black paper, so this edge is what shows the depth (owner chose "strong" over "medium"). Pressed buttons don't get it |

### Texture

**The web page (anodized aluminium).** The owner tuned it on a test page; the values are theirs, kept exactly, but for the day base (below).
`body` is `color.page` with `texture.page.image` blended `overlay` (`texture.page.blend`): a 300 px tiling SVG,
`feTurbulence` fractalNoise, baseFrequency 0.75 (one number: two stretch it into streaks), 2 octaves, averaged
to opaque grey by an `feColorMatrix`, then its contrast stretched by an `feComponentTransfer`, all with
`color-interpolation-filters="sRGB"` (in linearRGB the grain goes lighter and looks wrong). No gradient or
sheen: they banded on the night colour. The browser draws the SVG once into a tile; it is not a live filter on
an element.

| | Day | Night |
|---|---|---|
| base | `#dadbdd` (the owner's `#b5b8bc`, lightened in the same hue until muted and accent text reach 4.5:1 and the focus ring 3:1 on it; the owner kept the text colours) | `#1f2124` |
| seed | 7 | 4 |
| contrast (slope, intercept) | 3, −1 | 4, −1.5 |
| grain opacity (`opacity` on the SVG's `<rect>`) | 0.2 | 0.23 |

HomeDocs' dock fades in over what scrolls behind it with this same background, masked, not a flat colour (which would
show as a band without grain).

The grain's strength is the `opacity='…'` near the end of `texture.page.image` in `tokens/day.json` and
`tokens/night.json`. The web page no longer draws `texture.grain` and `texture.fibre`; the phone apps' native
page still does (below).

**Controls and the phone apps' page.**

The owner asked for a much tighter, closer grain, "more like matte sheen", in both themes. So each tile is
drawn at twice the size it is shown (`texture.*.tile`): on a high-density screen one grain is one device
pixel, and on an ordinary screen the browser averages it into a smooth matte. `contrast` narrows how far each
grain strays from the middle, which makes it even rather than speckled.

- `texture.grain`: one value per pixel (frequency 1, 1 octave, contrast 0.5), a 256 px tile shown at 128 px,
  opacity 16%; multiplied by day, overlaid at night.
- `texture.fibre`: woven. Short stretched fractal noise (frequency 0.06 × 0.18, 3 octaves) averaged with
  the same noise turned 90° (`weaveSeed` 11), so it runs across and down equally and reads as a fine, even
  mottle, not streaks; contrast 0.84; a 640 px tile shown at 320 px, opacity 22%, multiplied. The owner chose
  it over horizontal-only streaks ("too loose") and over no fibre (grain alone reads almost solid).
- `texture.control`: one value per pixel (frequency 1, 1 octave, contrast 0.5) on every control's face, a
  128 px tile shown at 64 px, opacity 24% multiplied by day, 38% overlaid at night.
- Replaced: the looser first textures (grain at 0.85 with 3 octaves, fibre at 0.012 × 0.045, control at 1.1),
  drawn at the size shown.
- All three are small images made once at build time and tiled; the page layers sit once behind the page.

### Motion: "crisp"

Chosen as the most responsive with a mouse. Rejected: "natural" (280 ms, small overshoot) and "playful"
(420 ms, large overshoot).

| Token | Value |
|---|---|
| `motion.press` | 40 ms, ease-out: a press always lands at once |
| `motion.release` | 160 ms, almost no overshoot (`cubic-bezier(.2,1.1,.4,1)` as the reference) |
| `motion.open` | 160 ms, same curve, opacity over 140 ms: menus and popovers |
| `motion.squish` | pebbles and slider thumbs scale to 95% when pressed (the slider thumb through the `scale` property, since React Aria positions it with `transform`) |
| `motion.hover` | brightness ×1.06 by day, ×1.15 at night |
| `motion.press.dim` | brightness ×0.93 |
| `motion.indeterminate` | 1200 ms, linear: one sweep of an indeterminate progress line (none with reduced motion) |
| `spring.crisp` | stiffness and damping for Motion, tuned to match `motion.release` when the first Motion use appears; phase 1 uses CSS transitions only |

## Interaction states

Every control has the five states the roadmap requires. React Aria marks them (`data-pressed`,
`data-hovered`, `data-focus-visible`, `data-disabled`); the design system styles them (ADR 0007).

- **Rest:** raised on its layer, with its elevation.
- **Hover** (mouse only): the face brightens (`motion.hover`). Rejected: lifting off the paper.
- **Pressed: pressed straight in.** Nothing moves and the label stays exactly where it is; the button sinks
  into the paper. Its outer shadow goes, `elevation.pressed` appears (a shadow inside the top and left edges),
  its lit top line turns dark (never the button's own colour, which looked like it grew upward), its night
  outline stays, and its face dims by the same amount on every button (a primary keeps its colour). Pebbles
  squish instead. A switch's thumb doesn't press at all: it stays flat and only slides. A checkbox is always pressed in, so
  pressing it changes nothing; it only brightens on hover. Rejected: dropping 1 px; changing colour when pressed (plain buttons looked deeper than the
  primary).
- **Keyboard focus:** a 1.5 px ring in `focus` with a 2 px gap, only for the keyboard (`:focus-visible`),
  never on a mouse click. Rejected: a 2 px terracotta ring (too heavy), light orange, light yellow, and the
  lighter day blue `#6aa8de` (2:1, under the 3:1 minimum).
- **Disabled** (shown, not objected to): flat, no shadow, on its layer's colour, label in `muted`, 60% opacity.
- Where a control has them, **on / selected** too: a switch's track fills with `accent.fill`; the chosen
  segment is a raised control in its well.

## Components (the base set, phase 1)

Each is built once in `packages/design` and shown in every state, day and night, on the style page.

| Component | Notes |
|---|---|
| Button | plain and primary; text, or an icon plus text |
| Pebble (icon button) | round, icon only; every icon-only control is a pebble |
| Segmented control | raised segments in a well (Timeline / Folders / People) |
| Switch | a track pressed into the page like a pressed button, and a flat round thumb that only slides (no press) |
| Text field and search field | wells |
| Menu and menu row | layer 2, opens with `motion.open`; rows can come in sections set apart by a line, with a note of plain text under them (what is going on: never a row to press) |
| Dialog | layer 3; its buttons on layer 4 |
| Bar | layer 1: toolbars and side panels |
| Checkbox | for lists and settings (not the grid's selection mark); always pressed in, filled with `accent.fill` when checked |
| Slider | for zoom and the like |
| Progress line | the one-line status with a thin bar |
| Setup | a fresh install's first screens, one card, a step at a time ("Step 1 of 3"): Auto start (the switch, already on), Tailscale (the shared sign-in; Later skips it), then the app's own step, which finishes it; Back on every step but the first |
| Tailscale sign-in | why, and Sign in with Tailscale; Connecting; what went wrong; once on the tailnet, the page's own part (Use on your phone's QR codes, the setup's address) |

## On Android (native screens)

HomePlay's screens are native (ADR 0037), so the same design is drawn in Compose by `apps/phone-shell/android`:
`PaperTheme` (the page with its two textures, Inter, the colours) and the paper controls (button, pebble, segmented
control, field, slider, bar, dialog, menu, tick box, and a thin line that can be slid). Nothing is copied by hand: the build reads
`packages/design/tokens/*.json`, and the textures and font are in `packages/design/android/res`. After changing the
textures run `pnpm --filter @home/design build:textures:android`; a test fails until it is done. A pebble can be a switch:
on, it is filled with `accent.fill` (shuffle, repeat). Every Android press buzzes as the pages' do. To look at the
screens without a phone: `./gradlew test -Pscreens` in `apps/homeplay/phone/android` draws them, day and night, into
`app/build/screens/`.

## Icons

Fine line: 24 px grid, 1.6 px strokes, round ends and joins, in `ink` (or `accent.onFill` on a primary).
Rejected: soft solid, engraved. Proposed set: Lucide (ISC licence, line icons on the same grid), with our own
icons drawn to the same rules where it lacks one.

## Accessibility

- Text contrast at least 4.5:1 (normal text) against the layer it sits on, checked for every token pair in
  both themes; non-text (focus ring, a switch's state, control edges that carry meaning) at least 3:1.
- The focus ring shows for every keyboard focus; nothing removes it.
- `prefers-reduced-motion`: no overshoot and no squish; states change at once.
- Touch targets at least 40 × 40 px (pebbles are 40 px; text buttons pad to it on touch screens).
- No hover tooltips: information is visible text; only an icon-only control may keep one, with the owner's
  approval. Every pebble has an accessible name.
- Day and night follow the system setting, with a choice in each app's settings (`ThemeSetting`: Theme, with System,
  Light and Dark; each device keeps its own); each sets the browser's
  `color-scheme`, so scrollbars and native parts match.

## Constraints carried over

- **Speed (ADR 0008).** A press lands in the same frame. Shadow and brightness changes are for the few chrome
  controls, never repeated across a grid. Textures are pre-rendered images: once behind the page, and a small tile on each
  control.
- **One family, three separate apps (ADR 0009).** The design language is the only thing that ties the apps
  together; there is no shared shell or app switcher.
- **Night has to stay dim for homeview,** used as a baby monitor at 3 a.m. Whether night "E" is dim enough
  there, or homeview needs a dimmer night, is checked in phase 5.
