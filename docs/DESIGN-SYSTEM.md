# Design system

Status: principles only. Tokens, textures, motion values and components are written in phase 1; this page
lists them as they're decided. The token source is one JSON file in `packages/design` (ADR 0006).

## Principles (the owner's words)

- Textured surfaces, real-world, natural-feeling buttons and interactions.
- Controls that press in and spring back.
- Soft layered shadows.
- Subtle grain or material textures.
- A consistent light direction.
- Nothing flat or generic.

## Carried over as constraints

- **No hover tooltips.** Information is visible text; only an icon-only control may keep one, with the owner's
  approval.
- **A dim night mode** that stays dim: homeview is used as a baby monitor at night (its old page was "low
  brightness, warm accent, nothing glaring").
- **Speed (ADR 0008).** Press feedback shows in the same frame and animates only `transform` and `opacity`.
  Textures are pre-rendered images or one layer behind the page, never a live filter per element.
- **Photo grids have no styling.** Tiles are plain images: no shadows, textures, borders, rounded corners,
  filters or press animation. Only the selection mark and a video's length are drawn over a tile, as simply
  as possible. The tactile style is for the chrome around the grid.
- **One family, three separate apps (ADR 0009).** The design language is the only thing that ties the apps
  together; there is no shared shell or app switcher.
- Behaviour comes from React Aria Components, which mark each control's state (pressed, hovered,
  focus-visible, disabled); the design system styles those states (ADR 0007).
- The old looks (homepix and homedocs' flat "Paper", homeview's night palette) are not the starting point.

## To define in phase 1

- Material and texture rules; the light direction.
- The token list: colour, type, spacing, radius, shadow and elevation, texture, motion.
- The motion spec as tokens: press depth, durations, spring stiffness and damping.
- The component list, each with its states: rest, hover, pressed, disabled, focus.
- Accessibility rules: contrast, focus visibility, reduced motion, touch target size.
