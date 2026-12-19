---
spec: function-overloads
source_seeds: [function-overloads.md]
---

# Spec: Function overloads

## Intent
An overloaded function's page shows the implementation's signature, which is usually typed `Any`
or not typed at all, and drops the `@overload` signatures that are the function's real contract.
The reference should show the overloads instead, one at a time, with a picker to move between
them.

## Scope
Module-level functions and methods that griffe reports overloads for, whether the overloads are
written in the module or in a `.pyi` stub. This covers the generated MDX, the model it is built
from, and the shipped `PdxFunction`, `PdxParameter` and `PdxReturns` components, plus the
components page in the docs site. Constructors are out, see Non-goals.

## Roads not taken
- One full card per overload: repeats the shared docstring once per overload, and the page grows
  fast.
- Types only in the signature, prose-only parameters and returns: loses the types even where every
  overload agrees on them.
- Overload signatures stacked in the band with no picker: needs no component change, but makes a
  long band and cannot let the parameter types follow one overload.
- Picker in a strip above the signature: gives the signature the full card width, but the extra
  row was not wanted. Chosen: the picker beside the signature, as previewed.

## Behavior

**Which functions.** A function or method is overloaded when griffe reports at least one
`@overload` for it. Everything below applies only to those. A function without overloads renders
exactly as it does today.

**The signature band.** An overloaded function's card shows one overload's `def` line at a time,
wrapped by the same 84-column rule as any definition, with type links for that overload. The
implementation's own signature is never shown. The overloads are in source order, and the first
one is selected when the page loads, including in the server-rendered HTML.

**The picker.** With two or more overloads, a dropdown sits at the right of the signature band,
beside the signature, labelled `overload N of M` for the selected one. Opening it lists every
overload; choosing one selects it. It closes on a choice, on a click outside it, and on Escape. A
signature line wider than the space left of the picker scrolls sideways inside the band, as a long
signature does today, and never overlaps the picker. With exactly one overload there is no
picker: the card shows that overload as a plain signature.

Each option in the list reads `name(...)` with the parameters that tell that overload apart from
the others: those whose annotation differs between overloads, or that only some overloads take,
each written `name: type`. When no parameter tells them apart, the option lists all of that
overload's parameters.

**What follows the selection.** The type and default shown on each parameter row, and the type on
the returns row, are the selected overload's. A parameter the selected overload does not take is
not shown at all, and the rule between rows closes over it. A parameter an overload leaves
unannotated shows no type for that overload.

**What does not change with the selection.** The description, examples, callouts, Raises, and every
parameter's and the return's prose come from the implementation's docstring and are the same for
every overload. A docstring written on an individual `@overload` is ignored. The table of contents
entry, the heading anchor, and the source block are unchanged: there is one entry per function, and
the source shown is the implementation's.

**Which parameters are listed.** The implementation's parameters, in its signature order, followed
by any parameter that some overload takes and the implementation does not, in the order they first
appear across the overloads. Each row's prose is its `Args:` entry, when there is one. A parameter
only the implementation has, such as a catch-all `*args`, is shown for no overload. The returns row
appears under the same rule as today, read against the overloads' return annotations instead of the
implementation's.

**Existing sites.** Generated pages keep working with components copied by an earlier
`fumero init`: the `definition` prop and each row's `type` and `value` carry the first overload's
values, so an old copy of the components shows the first overload as a plain card, never the
implementation's `Any`. The picker appears once the site re-runs `fumero init`.

**What changes for existing users.** No feature doc documents overload rendering. The observable
change is limited to overloaded functions and methods, whose pages move from the implementation's
signature and types to the overloads', and whose cards gain the picker after `fumero init` is
re-run. The changelog entry says to re-run `fumero init` to get the picker.

## Constraints
- No new dependencies, Python or npm. The picker is built from what React, fumadocs-ui and
  lucide-react already provide.
- No client JavaScript on a function that is not overloaded: its card stays a server component,
  and its generated MDX is byte-identical to what fumero writes today.

## Non-goals
- Overloaded constructors (`__init__` or `__new__`) on a class page: rendered as today. Seeded as
  `docs/sdlight/seeds/overloaded-constructors.md`.
- Showing a docstring written on an individual `@overload`.
- Remembering the selected overload across page loads, or linking to a specific overload.

## Acceptance criteria
1. A module function with two `@overload`s and an implementation typed `Any` generates a card
   whose first-rendered signature, parameter types and return type are the first overload's, and
   in which neither the implementation's signature nor its `Any` types appear.
2. Choosing the second overload in the picker shows its signature, its parameter types and
   defaults, and its return type, with type links where the types are documented.
3. A parameter only the second overload takes is absent while the first is selected and present
   with its type and prose while the second is selected, with no empty row or doubled rule.
4. The same holds for a method on a class page.
5. A function with exactly one `@overload` renders as a plain card showing that overload, with no
   picker.
6. Overloads declared in a `.pyi` stub next to the module are rendered the same way.
7. The description, examples, Raises, and parameter and return prose are the implementation
   docstring's, identical whichever overload is selected; an `@overload`'s own docstring appears
   nowhere on the page.
8. The picker sits beside the signature; a signature line wider than the band scrolls inside it
   without overlapping the picker; the list closes on a choice, an outside click and Escape.
9. Every option in the picker names the parameters that tell its overload apart, per Behavior.
10. Generating fumero's own reference, and any module without overloads, produces output
    byte-identical to before this change, and those cards load no client component.
11. The generated MDX for an overloaded function renders with the components as they were before
    this change, showing the first overload with no picker and no error.
12. `uv run pytest`, `ruff check`, `ruff format --check`, `ty check` and the docs build pass, with
    tests in the matching `tests/test_*.py` covering criteria 1, 3, 5, 6, 7, 9 and 10.
13. The `PdxFunction`, `PdxParameter` and `PdxReturns` pages in the docs site describe the overload
    props and show an overloaded example with a working picker.
14. No new entries in `pyproject.toml` dependencies or `docs/package.json`.

## Open questions
None.
