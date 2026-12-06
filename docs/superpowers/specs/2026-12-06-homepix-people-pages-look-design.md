# HomePix People pages: the look (short design)

Status: approved by the owner 2026-12-06 ("Sounds good"), building on `phase3/people-pages`.

## Why

The owner, on the iPhone, of the first People pages: "These do not look good at all, needs redesign". On a phone
the text ran to the screen's edge, the buttons were stacked in a jumble above the faces, and the faces (what the
page is about) were below the fold.

## Approaches (shown as phone mockups, a private canvas)

- Who is this? A: a one-line prompt with Skip, the faces, the naming in a bar at the bottom. **Chosen.**
- Who is this? B: the guess asked as a question with its faces ticked ("Is this Ann?", "Yes, 10 faces"). Not
  chosen: it changes how the page works, not only its look.
- Person A: a portrait header and a row of action buttons. Person B: a slim header, a strip of their faces, a More…
  menu. Person C: B with A-style buttons in a bar at the bottom. **C chosen** (the owner: "person b but maybe
  similar to who is this a with buttons").

## The design

- Every People page has 16 px side margins on a phone; its buttons sit in a bar at the bottom (the dock: the bar's
  layer, lit top edge, room for the phone's home line), not stacked above the content.
- Who is this?: a title line ("Someone new?", "Might be Ann", "Looks like Ann", "Is this Ann?") with a muted line
  under it ("Select the faces of one person"; the owner: no count of groups left, "not useful and adds clutter"; every "tick" in the pages is "select"), Skip beside them; the faces; the dock: the name
  field (its label hidden, "Their name" shown in it) with the Name button beside it; under them the name the group
  looks like as a button that names the selected faces, Most like selected and No one I know. The follow-up: No
  pictures of Ann here in place of Skip's row.
- A person's page: their name in the top bar (as now); "7,026 photos"; a strip of their faces most like them first
  with "Check all 7,210" (their faces page); the photos by month; the dock: Rename, Same person as…, Forget.
- Their faces: a muted line ("7,210 faces. Select the faces that aren't them."), the grid; the dock, once a face is
  selected: Not Ann, Someone else…, No one I know, Most like selected.
- The People list: as now, with the margins.
- Unchanged: what each button does, the wording of changes, Undo.

## The order of a group's faces (the owner, 2026-12-06)

The old app's order (the clearest face, then each the least like those before it) was meant to teach recognizing
the most per selection, but put the group's edge, where other people are, in the top rows. Of three ways shown
(a sure line with stepping; stepping alone with growing gaps; stricter groups) the owner chose the first: sure
faces (≥ 0.55 like the group's typical face) first, 1st, 4th, 7th… by likeness, then 2nd, 5th…, then the unsure
ones, most alike first. The follow-up's might-be faces: most alike first. Measured on the owner's index (counts
only): faces below the sure line among each group's first 12 went from 957 of 6,174 (16%) to 70 (1%).

## Left to the builder

Sizes and spacing from the design system's tokens; the strip's length (a row's worth, 12); the server gives a
person's faces most like them first, limited, for the strip, with how many there are.
