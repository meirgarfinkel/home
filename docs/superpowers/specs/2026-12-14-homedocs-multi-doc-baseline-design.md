# HomeDocs: a baseline for questions that need several documents

Status: done, merged (PR #44). The baseline, then (the owner's choice from it) the written answer reads the
search's best for questions about several things; see BAKEOFF "Across files".

## Why

The owner: questions that need more than one document should be more accurate. Before fixing anything, a simple
test shows where the app stands, and whether what fails is finding the files or writing the answer. "Just a base
test to see where we are at now"; the app isn't geared to any one kind of question (no traps, no look-alike
families).

## What

- **A family across four files** (made up, in the eval's household documents): the Porters' three children each
  have a summer-camp form (age, allergies), and a gym family membership lists the parents with their ages.
  Questions: everyone's ages added up, how many children, which children have an allergy, the children's
  average age.
- **Sums and comparisons across the household files already there**: insurance a year for the car, the
  apartment and the cabin; rent, internet and pet rent a month; the cabin's insurance against the renters'.
- A new question type, `multi-doc`; a couple held back. The 14 questions already needing two files stay.
- **The eval measures one more thing** for every question whose needed passages are in more than one file:
  the share of them among the passages the written answer read (`read_covered`), so a wrong answer is put
  down to finding or to writing.
- **The run**: the eval with the written answer, tuning and held back, on the app as it is; a table of the
  questions needing several files: every needed passage read or not, the written answer right or not. Changes
  the new files cause in the other questions' scores are reported.

## Approaches

Considered for the fix itself (a gather step, "tell me about" reused, searching in steps); the owner chose to
measure first. The fix is chosen with the owner from this baseline.

## Not

No change to search or the written answer here.
