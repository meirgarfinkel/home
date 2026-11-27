# Design System (Phase 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `packages/design`: one JSON token source that generates CSS variables for day and night,
pre-rendered paper textures, the base React components in every state, a style page that shows them all, and
tests that check contrast, behaviour and screenshots.

**Architecture:** Tokens live in DTCG JSON (`tokens/base.json`, `day.json`, `night.json`); Style Dictionary
turns them into one `dist/tokens.css` (day on `:root`, night under `[data-theme="night"]` and the system
dark setting) plus a typed `dist/tokens.js`. Components are thin wrappers over React Aria Components, styled
by plain CSS files keyed on React Aria's `data-*` state attributes, with a `forceState` prop so the style page
and screenshot tests can show every state without a pointer. Textures are PNG tiles generated at build time
from seeded noise.

**Tech Stack:** pnpm workspaces, Node 24 (mise), TypeScript 6, React 19, React Aria Components, Vite, Style
Dictionary 5, Vitest + Testing Library (jsdom), Playwright (Chromium screenshots), pngjs, lucide-react,
`@fontsource-variable/inter`.

**Spec:** `docs/DESIGN-SYSTEM.md` (the values), with ADR 0005 (monorepo rules), 0006 (tokens), 0007 (React),
0008 (speed), 0016 (licences).

## Global Constraints

- Work on branch `phase1/design-system`, made from `docs/foundation`. Commit after each task; never push.
- Every file under `packages/` starts with `// SPDX-License-Identifier: Apache-2.0` (or `/* ... */` in CSS,
  `<!-- ... -->` in HTML). `packages/LICENSE` is the Apache-2.0 text (copy `/usr/share/common-licenses/Apache-2.0`).
- Pin exact versions: `react@19.3.1`, `react-dom@19.3.1`, `react-aria-components@1.22.1`, `vite@8.4.0`,
  `style-dictionary@5.8.0`, `vitest@5.1.2`, `@playwright/test@1.65.1`, `pngjs@7.0.0`, `lucide-react@1.82.0`,
  `@fontsource-variable/inter@5.3.0`, `typescript@6.0.3`, `@vitejs/plugin-react` (current at install), `jsdom`,
  `@testing-library/react`, `@testing-library/user-event` (current at install). `packageManager: pnpm@10.12.1`.
  Node via `mise.toml` (`node = "24"`); run commands with mise's Node on PATH.
- Every CSS custom property is named `--ds-<token path with dots as dashes>` (e.g. `color.accent.fill` →
  `--ds-color-accent-fill`). Component classes are `ds-<component>` (e.g. `ds-button`).
- No colour, shadow, radius or duration literal in component CSS: only `var(--ds-...)`. (Checked by a test in Task 9.)
- Nothing is loaded from the internet at run time: the font comes from `@fontsource-variable/inter`, textures
  are local files.
- No hover tooltips anywhere. Every icon-only control has an accessible name.
- Never use real photos. The style page and tests use only generated colour squares.
- Only `transform`, `opacity`, `box-shadow`, `filter` and `background-color` may transition; durations come
  from the motion tokens; `prefers-reduced-motion: reduce` removes the squish and sets all durations to 0.
- No component in this package depends on an app; nothing in `apps/` exists yet.
- The Motion library is not added in phase 1 (YAGNI): every animation is a CSS transition on the motion
  tokens with `motion.curve`. `spring.crisp` is tuned when the first Motion use appears (Task 9 notes this in
  DESIGN-SYSTEM.md and TODO.md).
- Icons are `lucide-react`, drawn at 1.6 px strokes (`svg.lucide { stroke-width: 1.6 }` in `base.css`).

## Review Focus

- **Theme switching at run time:** a page that sets `data-theme="night"` on `<html>` after load must change
  every token, and removing it must fall back to the system setting. Test in Task 1 (CSS structure) and Task 9
  (screenshot with `prefers-color-scheme: dark` and no attribute).
- **Keyboard-only focus:** a mouse click must not show the focus ring; Tab must. Test in Task 4.
- **Pressed state never shifts the label:** the button's bounding box and the label's position are identical
  at rest and pressed. Test in Task 4 (computed `transform` is `none` while pressed) and Task 9 (screenshot).
- **Reduced motion:** with `prefers-reduced-motion: reduce`, transition durations are 0 and the pebble does not
  scale. Test in Task 3 (CSS contains the media block) and Task 9 (emulated screenshot of a pressed pebble).
- **Long labels and narrow screens:** a 30-character button label and a 320 px wide viewport must not
  overflow or clip the style page. Test in Task 9 (screenshot at 320 px).

---

## File Structure

```
mise.toml                         node = "24"
package.json                      private root; pnpm workspace scripts
pnpm-workspace.yaml               packages: ["packages/*"]
tsconfig.base.json                strict, jsx react-jsx, module esnext
.github/workflows/design.yml      CI for packages/design (path filters)
packages/LICENSE                  Apache-2.0
packages/design/
  package.json                    name "@home/design"; exports "./tokens.css", "./base.css", ".", "./textures/*"
  tsconfig.json
  vite.config.ts                  style page dev/build (root: style-page/)
  vitest.config.ts                jsdom, setup file
  playwright.config.ts            Chromium, webServer = vite preview of the style page
  tokens/base.json                theme-independent tokens
  tokens/day.json                 day values
  tokens/night.json               night values (same keys as day.json)
  scripts/build-tokens.ts         Style Dictionary → dist/tokens.css, dist/tokens.js, dist/tokens.d.ts
  scripts/make-textures.ts        seeded noise → textures/*.png
  src/contrast.ts                 WCAG contrast helpers
  src/theme.ts                    applyTheme()
  src/base.css                    font, page textures, focus ring, reduced motion
  src/components/<Name>.tsx       one component per file
  src/components/<name>.css       its styles
  src/index.ts                    exports every component and applyTheme
  style-page/index.html, main.tsx, StylePage.tsx, specimens.tsx
  test/*.test.ts(x)               Vitest
  e2e/style-page.spec.ts          Playwright screenshots (+ committed snapshots)
```

---

### Task 1: Workspace and the token build

**Files:**
- Create: `mise.toml`, `package.json`, `pnpm-workspace.yaml`, `tsconfig.base.json`, `packages/LICENSE`,
  `packages/design/package.json`, `packages/design/tsconfig.json`, `packages/design/vitest.config.ts`,
  `packages/design/tokens/{base,day,night}.json`, `packages/design/scripts/build-tokens.ts`
- Modify: `.gitignore` (add `packages/design/dist/`, `packages/design/test-results/`)
- Test: `packages/design/test/tokens.test.ts`

**Interfaces:**
- Produces: `dist/tokens.css` with every `--ds-*` variable; `dist/tokens.js` exporting
  `export const day: Record<string, string>`, `export const night: Record<string, string>`,
  `export const base: Record<string, string>` (keys are the dotted token paths, values the resolved CSS
  strings); script `pnpm --filter @home/design build:tokens`.

Token contents, from `docs/DESIGN-SYSTEM.md` (copy the values exactly; DTCG `$value` / `$type`):

- `day.json` / `night.json` (`color`): `layer.0`–`layer.4`, `well`, `ink`, `muted`, `accent.fill`,
  `accent.onFill`, `accent.text`, `focus`, `edge.light` (sheets: day white 95%, night white 13%),
  `edge.control` (controls' top line: day white 95%, night white 24%), `edge.dark` (day `transparent`, night
  black 85%), `shadow`, `shadow.deep`; plus `light.face` (day `none`, night
  `linear-gradient(rgba(255,255,255,.07), rgba(255,255,255,0) 60%)`), `light.facePebble` (day `none`, night
  `linear-gradient(160deg, rgba(255,255,255,.08), rgba(255,255,255,0) 60%)`), `motion.hover` (day `1.06`,
  night `1.15`), `texture.grain.opacity` (`0.16` both), `texture.grain.blend` (`multiply` / `overlay`),
  `texture.fibre.opacity` (`0.22`), `texture.control.opacity` (`0.24` / `0.38`), `texture.control.blend`
  (`multiply` / `overlay`).
- `base.json`: `type.*` (family `"Inter Variable", system-ui, sans-serif`; the five sizes/weights; body line
  height 1.5), `radius.*` (`button 11px`, `field 12px`, `menu 14px`, `bar 16px`, `dialog 18px`, `row 9px`,
  `round 50%`), `size.pebble 40px`, `size.target 40px`, `space.*` (2, 4, 6, 8, 10, 12, 16, 24, 32 px as
  `space.1`…`space.9`), `motion.press 40ms`, `motion.release 160ms`, `motion.open 160ms`, `motion.fade 140ms`,
  `motion.curve cubic-bezier(.2,1.1,.4,1)`, `motion.squish 0.95`, `motion.pressDim 0.93`, `focus.width 1.5px`,
  `focus.gap 2px`, and the elevation stacks as strings over variables, each raised one starting with
  `0 0 0 1px var(--ds-color-edge-dark)`:
  - `elevation.control`: `0 0 0 1px var(--ds-color-edge-dark), inset 0 1px 0 var(--ds-color-edge-control), 0 1px 1px var(--ds-color-shadow), 0 3px 6px -2px var(--ds-color-shadow)`
  - `elevation.bar`, `elevation.menu`, `elevation.dialog`, `elevation.pebble`, `elevation.well`,
    `elevation.pressed`: as in the spec's table, same pattern (pebble also adds `inset 0 1px 0 var(--ds-color-edge-control)`).

`build-tokens.ts` writes `tokens.css` in exactly this shape:

```css
/* SPDX-License-Identifier: Apache-2.0 */
:root { /* base + day */ }
:root[data-theme="night"] { /* night */ }
@media (prefers-color-scheme: dark) { :root:not([data-theme="day"]) { /* night */ } }
```

- [ ] **Step 1: Scaffold the workspace** (root files, `packages/design/package.json` with scripts
  `build:tokens`, `test`, `typecheck`; install the pinned dependencies). Run `pnpm install`. Expected: exits 0.
- [ ] **Step 2: Write the failing test** `test/tokens.test.ts`:

```ts
import { readFileSync } from "node:fs";
import { day, night, base } from "../dist/tokens.js";
const css = readFileSync(new URL("../dist/tokens.css", import.meta.url), "utf8");

test("day and night define the same tokens", () => {
  expect(Object.keys(night).sort()).toEqual(Object.keys(day).sort());
});
test("spec values come through", () => {
  expect(day["color.layer.0"]).toBe("#e6e8ea");
  expect(night["color.layer.0"]).toBe("#0e0f11");
  expect(day["color.accent.fill"]).toBe("#ad552b");
  expect(night["color.accent.text"]).toBe("#efb08c");
  expect(day["color.focus"]).toBe("#3a7fc2");
  expect(night["color.focus"]).toBe("#8cc2f0");
  expect(base["motion.release"]).toBe("160ms");
  expect(base["motion.squish"]).toBe("0.95");
});
test("css has day on :root and night for the attribute and the system setting", () => {
  expect(css).toMatch(/:root\s*\{[^}]*--ds-color-layer-0:\s*#e6e8ea/);
  expect(css).toMatch(/:root\[data-theme="night"\]\s*\{[^}]*--ds-color-layer-0:\s*#0e0f11/);
  expect(css).toMatch(/@media \(prefers-color-scheme: dark\)\s*\{\s*:root:not\(\[data-theme="day"\]\)\s*\{[^}]*--ds-color-layer-0:\s*#0e0f11/);
});
```

- [ ] **Step 3: Run it.** `pnpm --filter @home/design test tokens` → FAIL (no `dist/`).
- [ ] **Step 4: Write the tokens JSON and `scripts/build-tokens.ts`** (Style Dictionary 5, one instance per theme
  merging `base.json` + the theme file; `css/variables` format with `name/kebab` and the `ds` prefix for the
  bodies, assembled into the shape above; a JS map of path → value for `tokens.js` plus a `.d.ts`). Make the
  `test` script run `build:tokens` first.
- [ ] **Step 5: Run it.** `pnpm --filter @home/design test tokens` → PASS.
- [ ] **Step 6: Commit** `feat(design): token source and CSS build`.

### Task 2: Contrast checks

**Files:**
- Create: `packages/design/src/contrast.ts`
- Test: `packages/design/test/contrast.test.ts`

**Interfaces:**
- Consumes: `day`, `night` from `dist/tokens.js`.
- Produces: `contrastRatio(foreground: string, background: string): number` (WCAG 2 relative luminance;
  accepts `#rrggbb`).

- [ ] **Step 1: Write the failing test.** For each theme:

```ts
const text = ["color.ink", "color.muted", "color.accent.text"];
const textOn = ["color.layer.0", "color.layer.1", "color.layer.2", "color.layer.3", "color.well"];
// every text colour on every layer it may sit on: >= 4.5
// ink on layer.4: >= 4.5
// accent.onFill on accent.fill: >= 4.5
// focus on layer.0..layer.4: >= 3
test("known ratio", () => expect(contrastRatio("#000000", "#ffffff")).toBeCloseTo(21, 1));
```

  Use `test.each` over both themes and every pair above, with the pair in the test name.
- [ ] **Step 2: Run it.** `pnpm --filter @home/design test contrast` → FAIL (`contrastRatio` not defined).
- [ ] **Step 3: Implement `contrastRatio`** in `src/contrast.ts`.
- [ ] **Step 4: Run it.** → PASS. (If any pair fails, the token is wrong; fix the token in the JSON and in
  `docs/DESIGN-SYSTEM.md` together, never the threshold.)
- [ ] **Step 5: Commit** `test(design): contrast of every token pair`.

### Task 3: Textures, base CSS and theme switching

**Files:**
- Create: `packages/design/scripts/make-textures.ts`, `packages/design/src/base.css`,
  `packages/design/src/theme.ts`
- Test: `packages/design/test/textures.test.ts`, `packages/design/test/theme.test.ts`

**Interfaces:**
- Produces: `textures/grain.png` (160 × 160), `textures/fibre.png` (420 × 420), `textures/control.png`
  (120 × 120), RGBA, black with alpha from noise, tileable; `makeNoiseTile(opts: { size: number;
  frequencyX: number; frequencyY: number; octaves: number; seed: number; alpha: number }): Buffer` (PNG
  bytes); script `build:textures`.
- Produces: `applyTheme(choice: "day" | "night" | "system"): void` (sets or removes `data-theme` on
  `document.documentElement`).
- Produces in `base.css`: `@import "@fontsource-variable/inter";` first; `body` uses `--ds-type-family`, background `--ds-color-layer-0`, ink colour; a
  `body::before` with `grain.png` and a `body::after` with `fibre.png`, `position: fixed`, `pointer-events:
  none`, opacities and blends from the texture tokens; the shared focus ring rule
  `[data-focus-visible], .is-focus-visible { outline: var(--ds-focus-width) solid var(--ds-color-focus);
  outline-offset: var(--ds-focus-gap); }`; `svg.lucide { stroke-width: 1.6; }`; and the `prefers-reduced-motion: reduce` block that sets
  `--ds-motion-press`, `--ds-motion-release`, `--ds-motion-open`, `--ds-motion-fade` to `0ms` and
  `--ds-motion-squish` to `1`.

Noise values from the spec: grain frequency 0.85, 3 octaves, alpha 0.55; fibre 0.012 × 0.045, 4 octaves,
seed 7, alpha 0.5; control 1.1, 2 octaves, alpha 0.5. Use periodic value noise (wrap the lattice at the tile
size) so tiles repeat without seams, and a seeded PRNG (mulberry32) so builds are identical.

- [ ] **Step 1: Write the failing tests.**
  - `textures.test.ts`: `makeNoiseTile` with the same options twice gives identical bytes; a different seed
    gives different bytes; the decoded PNG is the requested size; the left column equals the column just past
    the right edge when the tile is sampled at `size` (tileable: compare `pixel(0, y)` with a tile generated
    at offset `size`, via an exported `noiseAt(x, y, opts)`); mean alpha of the grain tile is between 0.1 and
    0.6 of `alpha × 255`.
  - `theme.test.ts` (jsdom): `applyTheme("night")` sets `data-theme="night"`; `applyTheme("system")` removes
    the attribute.
- [ ] **Step 2: Run them.** → FAIL.
- [ ] **Step 3: Implement** `make-textures.ts` (exports `makeNoiseTile`, `noiseAt`; its main writes the three
  PNGs), `theme.ts` and `base.css`. Add `build:textures` to the `test` script's prebuild.
- [ ] **Step 4: Run them.** → PASS.
- [ ] **Step 5: Commit** `feat(design): paper textures, base styles, theme switching`.

### Task 4: Button and Pebble

**Files:**
- Create: `src/components/Button.tsx`, `src/components/button.css`, `src/components/Pebble.tsx`,
  `src/components/pebble.css`, `src/components/forceState.ts`, `src/index.ts`, `test/setup.ts`
- Test: `test/button.test.tsx`

**Interfaces:**
- Produces: `type ForcedState = "hovered" | "pressed" | "focus-visible" | "disabled"`;
  `forceStateClass(state?: ForcedState): string` (→ `""` or `"is-hovered"` etc.) for every component.
- Produces: `Button(props: Omit<RACButtonProps, "className"> & { variant?: "plain" | "primary"; icon?:
  ReactNode; forceState?: ForcedState })` → `<RACButton className="ds-button ds-button--{variant} …">`; the
  label is wrapped in `<span className="ds-button__label">`.
- Produces: `Pebble(props: Omit<RACButtonProps, "className" | "children" | "aria-label"> & { label: string;
  icon: ReactNode; forceState?: ForcedState })`: `label` is required and becomes `aria-label`.
- CSS (every state also matches its `is-*` class):
  - rest: `background-color: var(--ds-color-layer-2)` (a `.ds-dialog` descendant uses `layer-4`), primary
    `--ds-color-accent-fill` with `--ds-color-accent-onFill` text; `box-shadow: var(--ds-elevation-control)`;
    `background-image: var(--ds-light-face)`; a `::after` with `control.png` at the texture tokens; radius
    `--ds-radius-button`; `min-height: var(--ds-size-target)` on `(pointer: coarse)`.
  - hover: `filter: brightness(var(--ds-motion-hover))`.
  - pressed: `transform: none`; `box-shadow: 0 0 0 1px var(--ds-color-edge-dark), var(--ds-elevation-pressed)`;
    `filter: brightness(var(--ds-motion-pressDim))`; background colour unchanged; transition
    `var(--ds-motion-press)` ease-out; release transitions over `var(--ds-motion-release) var(--ds-motion-curve)`.
  - disabled: `box-shadow: none`, `background-image: none`, `background-color: var(--ds-color-layer-1)`,
    `color: var(--ds-color-muted)`, `opacity: .6`, no filter.
  - pebble: 40 px round, `elevation.pebble`, `light.facePebble`; pressed `transform: scale(var(--ds-motion-squish))`
    with `elevation.pressed`; icon 20 px.

- [ ] **Step 1: Write the failing tests** (`@testing-library/react` + `user-event`):
  - `Button` renders a `button` with class `ds-button ds-button--primary` for `variant="primary"`, default
    `ds-button--plain`.
  - `forceState="pressed"` adds `is-pressed`.
  - `Pebble` with `label="Back"` is found by `getByRole("button", { name: "Back" })`; omitting `label` is a
    type error (`// @ts-expect-error` line in the test file, checked by `typecheck`).
  - A mouse click does not set `data-focus-visible`; `user.tab()` to the button does.
  - Disabled (`isDisabled`) sets `data-disabled` and `onPress` is not called on click.
- [ ] **Step 2: Run them.** `pnpm --filter @home/design test button` → FAIL.
- [ ] **Step 3: Implement** both components, their CSS, `forceState.ts`, and export them from `src/index.ts`.
- [ ] **Step 4: Run them**, then `pnpm --filter @home/design typecheck`. → PASS, exit 0.
- [ ] **Step 5: Commit** `feat(design): Button and Pebble`.

### Task 5: Segmented control, Switch, Checkbox, Slider

**Files:**
- Create: `src/components/{SegmentedControl,Switch,Checkbox,Slider}.tsx` and their `.css`
- Modify: `src/index.ts`
- Test: `test/controls.test.tsx`

**Interfaces:**
- Consumes: `ForcedState`, `forceStateClass` (Task 4).
- Produces:
  - `SegmentedControl<T extends string>(props: { label: string; options: { id: T; label: string }[];
    selected: T; onChange: (id: T) => void })`: RAC `ToggleButtonGroup` (single selection, never empty) of
    `ToggleButton`s; the track is a well (`elevation.well`, `--ds-color-well`, radius `field`), the chosen
    segment is raised (`elevation.control`, `layer-2`), others are flat and transparent.
  - `Switch(props: RACSwitchProps & { forceState?: ForcedState })`: a well track (48 × 28, round); on fills
    with `accent.fill`; a raised round thumb (22 px) that moves 20 px over `motion.release`.
  - `Checkbox(props: RACCheckboxProps & { forceState?: ForcedState })`: an 18 px well box with radius 5 px; checked
    fills with `accent.fill` and shows a fine-line check in `accent.onFill`.
  - `Slider(props: RACSliderProps<number> & { label: string })`: a well track, an `accent.fill` filled part,
    and a 22 px raised round thumb with the pebble's press squish.

- [ ] **Step 1: Write the failing tests:** SegmentedControl with three options calls `onChange("folders")` when
  "Folders" is pressed and marks the selected one `aria-pressed="true"` (or `aria-checked`, whichever RAC
  renders; assert through `getByRole`); clicking the selected one again keeps it selected. Switch toggles
  `aria-checked` on click and on Space. Checkbox toggles on click. Slider's value moves by its `step` with the
  arrow keys and is announced via `getByRole("slider", { name })`.
- [ ] **Step 2: Run them.** → FAIL.
- [ ] **Step 3: Implement** the four components and CSS; export them.
- [ ] **Step 4: Run them** and `typecheck`. → PASS.
- [ ] **Step 5: Commit** `feat(design): segmented control, switch, checkbox, slider`.

### Task 6: Text field, Search field, Progress line

**Files:**
- Create: `src/components/{TextField,SearchField,ProgressLine}.tsx` and their `.css`
- Modify: `src/index.ts`
- Test: `test/fields.test.tsx`

**Interfaces:**
- Produces:
  - `TextField(props: RACTextFieldProps & { label: string; placeholder?: string; description?: string })`:
    the label is visible text above the well (no hover tip); the input is a well (`elevation.well`,
    `--ds-color-well`, radius `field`, placeholder in `muted`).
  - `SearchField(props: RACSearchFieldProps & { label: string; placeholder?: string })`: a well with a
    fine-line search icon and a clear pebble-less "×" button named "Clear search"; Escape clears.
  - `ProgressLine(props: { label: string; value?: number; maxValue?: number })`: one line of `type.tiny`
    text and a 3 px bar under it in `accent.fill` on a well; no `value` means indeterminate.

- [ ] **Step 1: Write the failing tests:** TextField is found by its label and typing updates the value;
  SearchField clears on Escape and on "Clear search"; ProgressLine renders `role="progressbar"` with
  `aria-valuenow` when `value` is given and without it when not, and shows `label` as visible text.
- [ ] **Step 2: Run them.** → FAIL.
- [ ] **Step 3: Implement** and export.
- [ ] **Step 4: Run them** and `typecheck`. → PASS.
- [ ] **Step 5: Commit** `feat(design): text field, search field, progress line`.

### Task 7: Bar, Menu, Dialog

**Files:**
- Create: `src/components/{Bar,Menu,Dialog}.tsx` and their `.css`
- Modify: `src/index.ts`
- Test: `test/overlays.test.tsx`

**Interfaces:**
- Produces:
  - `Bar(props: { label: string; children: ReactNode })`: RAC `Toolbar` with `aria-label`; layer 1,
    `elevation.bar`, radius `bar`, padding `space.4`, gap `space.5`.
  - `Menu(props: { label: string; trigger: ReactElement; items: { id: string; label: string;
    description?: string; isDisabled?: boolean }[]; onAction: (id: string) => void })`: RAC `MenuTrigger` +
    `Popover` + `Menu`; popover is layer 2 with `elevation.menu`, radius `menu`; the focused row is layer 3,
    radius `row`; `description` is a second line in `muted` `type.small`. Opening: scale from `.92` and
    `translateY(-6px)` to none over `motion.open` with `motion.curve`, opacity over `motion.fade`, via RAC's
    `data-entering` / `data-exiting`.
  - `Dialog(props: { title: string; isOpen: boolean; onOpenChange: (open: boolean) => void; children:
    ReactNode; actions: ReactNode })`: RAC `ModalOverlay` + `Modal` + `Dialog`; layer 3 with
    `elevation.dialog`, radius `dialog`; `title` in `type.title`; buttons inside use layer 4 (Task 4's CSS).
  - The surfaces are plain classes too, `ds-menu__popover`, `ds-menu__row` and `ds-dialog__surface`, so the
    style page can draw them inline without opening an overlay (Task 8).

- [ ] **Step 1: Write the failing tests:** Bar has `role="toolbar"` and its name; arrow keys move focus
  between its buttons. Menu opens on trigger press, shows item labels and descriptions as text, calls
  `onAction("organize")` and closes when that row is chosen, closes on Escape, and returns focus to the
  trigger. Dialog renders with `role="dialog"` named by `title`, closes on Escape via `onOpenChange(false)`,
  and keeps focus inside while open.
- [ ] **Step 2: Run them.** → FAIL.
- [ ] **Step 3: Implement** and export.
- [ ] **Step 4: Run them** and `typecheck`. → PASS.
- [ ] **Step 5: Commit** `feat(design): bar, menu, dialog`.

### Task 8: Style page

**Files:**
- Create: `packages/design/vite.config.ts`, `style-page/index.html`, `style-page/main.tsx`,
  `style-page/StylePage.tsx`, `style-page/specimens.tsx`
- Test: `test/style-page.test.tsx`

**Interfaces:**
- Consumes: every component, `applyTheme`, `forceStateClass` (Tasks 3–7).
- Produces: `StylePage()`: a page with a theme choice (a `SegmentedControl`: Day / Night / System, using
  `applyTheme`), then one section per component (`<section aria-labelledby>` with an `<h2>` naming it). Each
  section shows the component in every state, each specimen with its state written under it as visible
  text: rest, hover, pressed, focus, disabled (and on/selected where it has one), using `forceState`. Plus:
  a "Long label" specimen with a 30-character button label; a layers specimen (page, bar, an open-looking menu
  and dialog drawn inline, not as overlays); and a strip of 14 plain colour squares standing in for the photo
  grid, with no styling. `data-testid="section-<component>"` on each section. Scripts: `dev` (`vite`),
  `build:page` (`vite build`), `preview` (`vite preview --port 4317 --strictPort`).

- [ ] **Step 1: Write the failing test:** rendering `StylePage` shows a heading for each of Button, Pebble,
  Segmented control, Switch, Checkbox, Slider, Text field, Search field, Progress line, Bar, Menu, Dialog; each
  of those sections contains the visible words "rest", "hover", "pressed", "focus" and "disabled" (Bar and
  Dialog: "rest" only); choosing "Night" sets `data-theme="night"`.
- [ ] **Step 2: Run it.** → FAIL.
- [ ] **Step 3: Implement** the style page. Check by eye with `pnpm --filter @home/design dev`, day and night.
- [ ] **Step 4: Run it**, plus `pnpm --filter @home/design build:page`. → PASS, exit 0.
- [ ] **Step 5: Commit** `feat(design): style page`.

### Task 9: Screenshot tests, token-only CSS check, CI and docs

**Files:**
- Create: `packages/design/playwright.config.ts`, `packages/design/e2e/style-page.spec.ts` (and its committed
  `-snapshots/`), `packages/design/test/css-literals.test.ts`, `.github/workflows/design.yml`
- Modify: `CLAUDE.md` (Layout: `packages/design` exists; Running and testing: the commands below),
  `docs/DESIGN-SYSTEM.md` (status line: built; the component list links to the style page), `docs/ROADMAP.md`
  (phase 1 done only if every check passes), `docs/TODO.md`, `docs/SESSION-LOG.md`

**Interfaces:**
- Consumes: the style page (Task 8), served by `preview` on port 4317.

- [ ] **Step 1: Write the screenshot spec.** Playwright, Chromium only, `reducedMotion` default unless
  stated, `animations: "disabled"`, viewport 1280 × 900. One screenshot per `section-<component>` for each
  of: day (`data-theme="day"`), night (`data-theme="night"`), and system dark (`colorScheme: "dark"`, no
  attribute; must equal the night one). Plus: the whole page at 320 × 800, asserting
  `document.documentElement.scrollWidth <= 320`; a real press (`mouse.down()` on a Button) asserting the
  label's `getBoundingClientRect()` equals its rest rect and computed `transform` is `none`; with
  `reducedMotion: "reduce"`, a pressed Pebble's computed `transform` is `none` and `transition-duration` is
  `0s`; a mouse click on a Button shows no outline, `keyboard.press("Tab")` does.
- [ ] **Step 2: Write the literal check** `css-literals.test.ts`: in every `src/components/*.css` file, with
  comments removed, there is no colour literal (`#` hex, `rgb(`, `rgba(`, `hsl(`, named colours other than
  `transparent` and `currentColor`), no duration literal (`/\b\d+(\.\d+)?m?s\b/` outside `var(...)`), and
  every `border-radius` value is a `var(--ds-radius-…)`. Run it: it passes if Tasks 4–7 kept the rule; fix the
  CSS (not the test) if not.
- [ ] **Step 3: Generate the baselines** with `pnpm --filter @home/design exec playwright test
  --update-snapshots`, look at each image (day, night, 320 px), then run `pnpm --filter @home/design exec
  playwright test` → PASS.
- [ ] **Step 4: Write `.github/workflows/design.yml`**: on push and pull request with `paths:
  ["packages/**", "pnpm-lock.yaml", "package.json", ".github/workflows/design.yml"]`; sets up Node 24 and
  pnpm 10.12.1; runs `pnpm install --frozen-lockfile`, `pnpm --filter @home/design typecheck`,
  `pnpm --filter @home/design test`, installs Chromium, runs the Playwright tests, uploads the diff images on
  failure. (A shared-package change runs everything; there are no apps yet, so this is everything.)
- [ ] **Step 5: Update the docs** listed above: CLAUDE.md gains `pnpm install`, `pnpm --filter @home/design
  dev` (style page), `… test`, `… typecheck`, `… exec playwright test`; DESIGN-SYSTEM's status says what is
  built; TODO and SESSION-LOG get today's entry with the next step (phase 2).
- [ ] **Step 6: Run everything once more:** `pnpm --filter @home/design typecheck && pnpm --filter
  @home/design test && pnpm --filter @home/design exec playwright test` → all pass.
- [ ] **Step 7: Commit** `test(design): screenshots, CSS token check, CI; docs`.
