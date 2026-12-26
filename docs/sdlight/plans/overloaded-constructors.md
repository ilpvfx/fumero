---
plan: overloaded-constructors
spec: docs/sdlight/specs/overloaded-constructors.md
---

# Plan: Overloaded constructors

## Approach
This reuses what function overloads built. In `parse.py`, `_constructor` stops reading the
constructor without its overloads; instead `_function` learns to read a constructor's overloads as
calls, so each `Overload` of a constructor carries the call a reader writes (`Client(host: str)`,
wrapped like `Class.definition`) and a label named after the class. `Class.definition` becomes the
first overload's call, and the constructor's parameters take the first overload's types exactly as a
function's do, with their prose found by the constructor's existing rules plus the class
docstring's `Args:` read directly, so a parameter only an overload takes is described too. The
template passes the same `overloads` props to `PdxConstructor` and to its rows as it does for a
function, and `PdxConstructor` gets the picker through the `PdxOverloadCard` that `PdxFunction`
already uses. The alternative, a second set of constructor-only fields on `Class` holding the calls
and labels, was set aside: it would duplicate `Overload` for no gain.

## Spec coverage
- B1 Affected when the constructor fumero picks today has at least one overload; others as today (Steps 1, 3)
- B2 Band shows one overload's call, no receiver or return type, 84-column wrap, source order, first selected also in server HTML, implementation never shown (Steps 1, 2, 3)
- B3 Same picker beside the call; labels `ClassName(...)` by the function rule; one overload means a plain call (Steps 1, 2, 3)
- B4 Rows follow the selection; absent parameters hidden with the rule closing; implementation order then overload-only; implementation-only shown for no overload, asserted in Steps 1 and 3 and checked in the browser in Step 2 (Steps 1, 2, 3)
- B5 Row prose from class `Args:`, dataclass `Attributes:` and the constructor's docstring in today's precedence, overload-only parameters included; overload docstrings ignored (Step 1)
- B6 Section shown when any overload takes a parameter; a no-parameter overload shows its call and no rows (Steps 1, 2, 3)
- B7 Old components show the first overload as a plain card; overload-only parameters listed with their prose and without a type, asserted in Steps 1 and 3 and built in Step 4 (Steps 1, 3, 4)
- B8 `Class.definition`, constructor types and `Class.constructor.overloads` change for overloaded constructors only; picker after `fumero init`; changelog says so (Steps 1, 3, 5)
- C1 No new dependencies (Steps 2, 5)
- C2 Classes without an overloaded constructor: no client component, byte-identical MDX (Steps 2, 3)
- A1 First-rendered call and row types are the first overload's; no `Any`, no `self` (Steps 1, 3)
- A2 Choosing the second overload shows its call, types, defaults and links (Steps 2, 4)
- A3 Overload-only parameter absent then present with type and class-docstring prose; no empty row or doubled rule (Steps 1, 2, 3, 4)
- A4 Labels name the class and the distinguishing parameters (Step 1)
- A5 One overload renders a plain Constructor card with no picker (Steps 1, 3)
- A6 Overloaded `__new__` without `__init__` renders the same (Step 1)
- A7 Constructor overloads from a `.pyi` stub render the same (Step 1)
- A8 `Client()` and `Client(host: str)`: section shown; `Client()` selected shows the call and no rows (Steps 1, 2, 3)
- A9 Dataclass `Attributes:` still reaches the row without overloads; precedence kept with them (Step 1)
- A10 Fumero's own reference and classes without overloaded constructors byte-identical, no client component (Steps 2, 3)
- A11 Overloaded constructor MDX renders with the previous components (Step 4)
- A12 pytest, ruff check, ruff format --check, ty check and the docs build pass; tests cover A1, A3, A4, A5, A6, A7, A8, A9, A10 (Steps 1 to 5)
- A13 `PdxConstructor` docs page describes `overloads` and shows a working picker (Step 4)
- A14 No new entries in `pyproject.toml` dependencies or `docs/package.json` (Step 5)
- B9 Parameters no overload takes are left out for functions, methods and constructors (Step 7)
- A15 Such a parameter is not listed, with one overload or several (Step 7)

## Steps

### Step 1. Read a constructor's overloads as calls
Verify: new tests in `tests/test_parse.py`, with `parse_class` on:
- a class with two overloaded `__init__`s, an `Any` implementation that also takes `**options`,
  an overload-only keyword parameter described only in the class docstring's `Args:`, and a
  docstring on one overload. Assert
  `Class.definition` is the first overload's call with no `self` and no `Any`; each
  `constructor.overloads` entry's `definition` is its call; the labels are `Client(host: str)`
  style; the constructor's parameters are in implementation-then-overload-only order with the first
  overload's types; the overload-only parameter carries the class docstring's prose and no type, since the first
  overload does not take it; `options`, which no overload takes, is listed with no type; the overload's own docstring appears in no field;
- a class with one overload (plain call from it), an overloaded `__new__` with no `__init__`, and
  constructor overloads in a `.pyi` stub, each read the same way;
- a class with overloads `Client()` and `Client(host: str)`, whose constructor lists `host`;
- a dataclass with `Attributes:` and no overloads, whose rows still carry the attribute prose, and
  an overloaded class whose `__init__` docstring, class `Args:` and `Attributes:` each describe one
  parameter, which keep today's precedence.

The existing constructor tests, including the one asserting an overloaded constructor is read from
its implementation, are updated or replaced to match. All four checks pass; `uv run fumero generate
fumero` leaves `docs/content/docs/api` unchanged apart from regenerated docstrings of changed public
items.

Change: `_function` in `src/fumero/parse.py` takes an optional `call` name. With it, each overload's
`definition` is built with `_definition(f"{call}(", _parameter_parts(overload), "", width)`, its
`returns` is `None`, its label uses `call`, and the function's own `definition` is left as the
implementation's. `_constructor` reads with overloads and `call=cls.name`, and fills missing prose
from the constructor's docstring, then the class docstring's `Args:` read with
`_parameter_descriptions` on the class, then `Attributes:`, matching today's order. `parse_class`
sets `Class.definition` to the first overload's call when the constructor has overloads.
`Overload.definition`'s docstring in `model.py` says a constructor's is the call.

Closes: B1, B2, B3, B4, B5, B6, B7 (model side), B8 (model side), A1, A3, A4, A5, A6, A7, A8, A9.

### Step 2. Teach PdxConstructor the picker
Verify: `uv run pytest tests/test_component.py` passes. `uv run fumero init
docs/src/components/mdx` writes the copies and `cd docs && npm run build` passes. A temporary page
(not committed) with an overloaded `PdxConstructor` of two overloads, one of them taking no
parameters, a row whose `overloads` is `null` for both, plus a plain `PdxConstructor`, is checked in the browser, by the user if the browser
extension is not connected: the picker sits beside the call, switching swaps the call and the row
types and defaults, an overload-only row appears and disappears with no doubled rule, the row that is `null` for
both stays hidden whichever overload is chosen, the
no-parameter overload shows its call and no empty padded body, and the plain card is unchanged. The
plain card's page holds no reference to `pdx-overloads`.

Change: in `src/fumero/assets/pdx-components.tsx`, `PdxConstructor` takes optional `name` and
`overloads` (`{ definition, label, links }[]`). With two or more overloads it renders through
`PdxOverloadCard` with every call highlighted on the server, keeping its rows container, which hides
itself when no row is shown. Without them it renders as today. Commit the copies under
`docs/src/components/mdx/`.

Closes: B2, B3, B4, B6 (component side), C1, C2 (component side), A2, A3, A8 (component side),
A10 (component side).

### Step 3. Write the constructor's overloads into the class page
Verify: tests in `tests/test_render.py` render a package with an overloaded `__init__` (two
overloads, one taking an overload-only parameter, and an implementation that also takes
`**options`), a single-overload constructor, a `Client()` and
`Client(host: str)` pair, and a plain class, and assert: the overloaded `PdxConstructor` carries
`name` and `overloads` with per-overload calls, labels and links, and `definition` is the first
call; its rows carry `overloads` with `null` where an overload lacks the parameter and `type` and
`value` from the first, the overload-only row has no `type` or `value` prop and keeps its prose, and the `options` row's
`overloads` is `null` for every overload; no `Any` from the implementation; the single-overload and plain classes
carry no `overloads` and no `name` on `PdxConstructor`; the `Client()` pair renders the Constructor
section. The existing render tests pass, and `uv run fumero generate fumero` leaves `git status`
clean under `docs/content/docs/api`.

Change: `src/fumero/templates/class.mdx.jinja` passes `name=class.name` and
`overloads=overload_signatures(class.constructor)` to `PdxConstructor`, and
`parameter_rows(class.constructor.docstring.parameters, class.constructor)`. `name` is passed only
when there are overloads, so plain output does not change. The render helpers already handle a
`Function` with overloads; any change they need for calls is made in `render.py`.

Closes: B1, B2, B3, B4, B6, B7, B8 (output side), C2, A1, A3, A5, A8, A10.

### Step 4. Document the constructor picker
Verify: `cd docs && npm run build` passes; on the dev server the `PdxConstructor` page shows an
overloaded example whose picker switches the call and the rows, checked in the browser (by the user
if the extension is not connected). In a worktree of this branch with `main`'s
`pdx-components.tsx` and no `pdx-overloads.tsx`, the docs build passes and the example, which
includes a row only the second overload takes, renders the first overload as a plain card with no
error, that row listed with its prose and no type.

Change: `docs/content/docs/components/pdx-constructor.mdx` gains a section on overloads with a
working example and its code, and its API table lists `name` and `overloads`, noting that sites
re-run `fumero init` for the picker.

Closes: B7, A2, A3, A11, A13.

### Step 5. Check the whole and the dependencies
Verify: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run ty check`, and
`cd docs && npm ci && npm run build` all pass on the branch; `git diff main -- pyproject.toml
docs/package.json` shows no added dependency. When the user asks for the PR, its title is a `feat:`
that says to re-run `fumero init`, as decided for function overloads.

Change: none beyond fixes the checks turn up.

Closes: B8, C1, A12, A14.

### Step 6. Keep today's prose for classes without overloaded constructors
Verify: a test in `tests/test_parse.py` parses a class without overloads whose docstring has `Args:`
then `Other Parameters:`, and one with `Keyword Args:`, and asserts the rows carry exactly the prose
they did before this feature (the `Args:` row empty, the later section's row filled), and an
overloaded class whose overload-only parameter is described only in the class `Args:` still gets
that prose. The sample package the final review used renders identically to commit 75084c2. All
four checks pass.

Change: `_constructor` in `src/fumero/parse.py` fills missing prose from the class's parsed
`docstring.parameters` as before, and reads the class docstring directly with
`_parameter_descriptions` only for a parameter the implementation does not take.

Closes: C2, A10, A9, B5.

### Step 7. Leave out parameters no overload takes
Verify: tests in `tests/test_parse.py` and `tests/test_render.py` assert that a parameter only the
implementation has (`**options`, `*args`) is absent from an overloaded function's and an overloaded
constructor's parameter list and page, with one overload and with several; that a constructor whose
overloads take no parameters while the implementation takes `*args` renders no Constructor section;
and the earlier tests that expected such rows are updated. A function or class without overloads is
unchanged. All four checks pass, and `uv run fumero generate fumero` leaves the reference unchanged.

Change: `_take_signature_from_overloads` in `src/fumero/parse.py` drops a parameter no overload takes,
and its docstring says so. The section condition in `class.mdx.jinja` then needs no change.

Closes: B4, B6, B7, B9, A15.

## Decisions
- 2026-12-19: Commit on the existing `feat/overloaded-constructors` branch, the top of the
  `gh stack`, rather than a new `overloaded-constructors` branch, as decided for function overloads.
- 2026-12-19: If the browser extension is not connected, the browser checks go to the user and the
  step stops until they confirm, as decided for function overloads.
- 2026-12-19: The changelog line is met at PR time by a `feat:` title naming `fumero init`, as
  decided for function overloads.
- 2026-12-19: Prose precedence is today's code order: the constructor's own `Args:`, then the class
  docstring's `Args:`, then `Attributes:`. The spec's listing order was not meant to change it (B5).
- 2026-12-19: An overloaded constructor's own `Function.definition` stays the implementation's
  `def __init__` line; only `Class.definition` and the overloads' calls are shown.
- 2026-12-19: `Overload.definition` holds a `def` line for a function and a call for a
  constructor, documented on the field.
- 2026-12-19: `PdxConstructor` gains a `name` prop, passed only with overloads, for the picker's
  accessible name.
- 2026-12-19: A constructor whose overloads all take no parameters while the implementation takes
  `*args` shows the section with no rows for every overload; left as is. Superseded on 2026-12-20
  by dropping implementation-only parameters (Step 7).
- 2026-12-20 (final review): Classes without an overloaded constructor keep today's output exactly,
  including a class docstring with `Args:` followed by `Other Parameters:` or `Keyword Args:`, where
  only the last section's prose reaches the rows. Only a parameter the implementation does not take
  reads the class docstring directly (Step 6). The merged-sections fix is seeded for later.
- 2026-12-20 (final review): A parameter only the implementation has, one no overload takes, is
  left out of the parameter list of an overloaded function or constructor, for any number of
  overloads. This reverses the function-overloads decision that kept such parameters in the model,
  and with it the Constructor section is skipped when no overload takes a parameter (Step 7).
- 2026-12-20 (final review): "Old components" in B7 means the released components on `main`.
- 2026-12-20 (second final review): The spec is amended to sanction leaving out parameters no
  overload takes for functions and methods as well (a Behavior paragraph, a narrowed Non-goal, and
  A15), which Step 7 closes.

## Risks
None open.
