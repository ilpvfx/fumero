---
plan: function-overloads
spec: docs/sdlight/specs/function-overloads.md
---

# Plan: Function overloads

## Approach
The overloads are read where everything else is, in `parse.py`, into a new plain `Overload`
dataclass on `Function`: one per overload, holding its wrapped definition, its picker label, its
parameters and its return as `Property` values. The function's existing fields are then filled from
the first overload, so `definition`, each parameter's type and default, and the return type are the
first overload's, and anything that reads the model or renders it with today's components sees the
first overload rather than the implementation. The template adds an `overloads` prop to
`PdxFunction`, `PdxParameter` and `PdxReturns` only when there are two or more overloads; with
fewer, the MDX is exactly what is written today. The picker's state lives in a new client file,
`pdx-overloads.tsx`, shipped by `fumero init` next to the two existing files: the server components
highlight every overload's signature and types and hand them to a client provider and to client
slots that show the selected one. The obvious alternative, a picker built from radio inputs and CSS
alone, was set aside because the spec asks for the list to close on an outside click and on
Escape, which needs script.

## Spec coverage
- B1 Overloaded when griffe reports at least one overload; others render as today (Steps 1, 5)
- B2 Band shows one overload's wrapped def line and its links; implementation never shown; source order; first selected, also in server HTML (Steps 2, 4, 5)
- B3 Picker beside the signature, `overload N of M`, lists every overload, closes on choice, outside click and Escape; long lines scroll inside the band; one overload means no picker (Steps 4, 5)
- B4 Option label names the distinguishing parameters, or all of them when none distinguish (Step 3)
- B5 Row types, defaults and return type follow the selection; absent parameters hidden with no doubled rule; unannotated shows no type (Steps 4, 5)
- B6 Description, examples, callouts, Raises and prose from the implementation; overload docstrings ignored; one TOC entry, same anchor, implementation source (Steps 2, 5)
- B7 Parameter order: implementation's, then overload-only in first-appearance order; implementation-only shown for no overload; returns row under today's rule against the overloads' annotations (Step 2)
- B8 Old components show the first overload as a plain card; picker after re-running `fumero init` (Steps 2, 5, 6)
- B9 Only overloaded functions change; changelog entry says to re-run `fumero init` (Steps 5, 7)
- C1 No new dependencies (Steps 4, 7)
- C2 No client JavaScript on a function that is not overloaded; its MDX byte-identical (Steps 4, 5)
- A1 Two overloads and an `Any` implementation: first overload's signature and types, no `Any` (Steps 2, 5)
- A2 Choosing the second overload shows its signature, types, defaults, return type and links (Steps 4, 6)
- A3 Overload-only parameter absent then present, no empty row or doubled rule (Steps 2, 4, 5, 6)
- A4 Same for a method on a class page (Steps 1, 5)
- A5 Exactly one overload renders as a plain card with no picker (Steps 2, 5)
- A6 Overloads from a `.pyi` stub render the same (Steps 1, 5)
- A7 Shared prose identical across overloads; an overload's own docstring appears nowhere (Steps 2, 5)
- A8 Picker beside the signature; wide lines scroll without overlap; closes on choice, outside click, Escape (Steps 4, 6)
- A9 Every option names its distinguishing parameters (Step 3)
- A10 Fumero's own reference and modules without overloads byte-identical, no client component on those cards (Steps 4, 5)
- A11 Overloaded MDX renders with the previous components: first overload, no picker, no error (Step 6)
- A12 pytest, ruff check, ruff format --check, ty check and the docs build pass; tests cover A1, A3, A5, A6, A7, A9, A10 (Steps 1 to 7)
- A13 Docs pages for `PdxFunction`, `PdxParameter` and `PdxReturns` describe the props and show a working picker (Step 6)
- A14 No new entries in `pyproject.toml` dependencies or `docs/package.json` (Step 7)

## Steps

### Step 1. Read each overload into the model
Verify: new tests in `tests/test_parse.py` load a module with two overloaded functions, one with its
overloads in the module and one with them in a `.pyi` stub beside it, plus a class with an
overloaded method, and assert that `parse_function` returns one `Overload` per overload in source
order, each with its own definition (receiver dropped), parameters with their annotations and
defaults, and return annotation. A function without overloads has an empty `overloads` list. All
four checks pass.

Change: add `Overload` to `src/fumero/model.py` (fields `definition`, `label`, `parameters`,
`returns`, documented like the other dataclasses, added to `__all__`) and `overloads:
list[Overload]` with an empty default to `Function`. In `src/fumero/parse.py`, `parse_function`
reads `function.overloads` and builds each with `parse_function_definition`, `_parameter_property`
over `_callable_parameters`, and `_return_property`. `label` is left empty here.

Closes: B1, A4, A6 (model side).

### Step 2. Fill the function from its overloads
Verify: tests in `tests/test_parse.py` for an overloaded function whose implementation is typed
`Any`: `Function.definition` is the first overload's; `docstring.parameters` lists the
implementation's parameters in its order then any overload-only parameter in first-appearance order,
each typed and defaulted as in the first overload and with no type where the first overload lacks
it; `docstring.returns` carries the first overload's annotation and the `Returns:` prose, and is
dropped by the same `_worth_a_section` rule. The description, Raises and examples are the
implementation's, and a docstring on an `@overload` appears in no field. A function with exactly one
overload is filled the same way. Fumero's own parse output is unchanged (existing tests pass).

Change: in `parse_function`, when `overloads` is not empty, replace `definition`, rebuild the
parameter list in the order above, and set each parameter's `annotation`, `value` and `types`, and
the return's `annotation` and `types`, from the first overload, keeping the descriptions
`parse_docstring` read from the implementation. A parameter only the implementation has stays in the
list with its prose; the template hides it for every overload in Step 5.

Closes: B2, B6, B7, B8 (model side), A1, A3, A5, A7 (model side).

### Step 3. Label each overload for the picker
Verify: tests in `tests/test_parse.py` assert labels for: overloads differing in one parameter's
type (`search(text: str)` and `search(text: Iterable[str])`); overloads where one takes an extra
parameter (`parse(value: str)` and `parse(value: bytes, encoding: str)`); and overloads differing
only in return type, whose labels list every parameter.

Change: a helper in `parse.py` that, given all of a function's overloads, writes each `label` as
`name(` plus the distinguishing parameters as `name: type` joined by commas plus `)`, falling back to
all of that overload's parameters when none distinguish it.

Closes: B4, A9.

### Step 4. Teach the components to switch overloads
Verify: `uv run pytest tests/test_component.py` passes with the test updated to expect three files
from `init`, and the no-palette test applied to the new file too. `uv run fumero init
docs/src/components/mdx` writes the copies and `cd docs && npm run build` passes. A temporary page
(not committed) exercising two overloads with an overload-only parameter is checked in the browser
on the dev server: the picker sits right of the band, shows `overload 1 of 2`, switches signature,
types, defaults and return, hides the absent row with no doubled rule, closes on choice, outside
click and Escape, and a line wider than the band scrolls under the band without overlapping it.
A card without `overloads` renders exactly as before and its HTML holds no client reference.

Change: new `src/fumero/assets/pdx-overloads.tsx`, marked `'use client'`, with a provider holding
the selected index and the dropdown, a slot that shows the variant for the selected overload, and a
row wrapper that renders nothing when the selected overload lacks the parameter. In
`pdx-components.tsx`, `PdxFunction` takes an optional `overloads` array of `{ definition, label,
links }` and, when given, renders its band through the provider with every signature highlighted on
the server; `PdxParameter` takes an optional `overloads` array of `{ type, value, links }` or `null`
per overload; `PdxReturns` takes an optional `overloads` array of `{ type, links }`. Without
`overloads` each keeps its current server-only path. `component.py` gains the third file in `init`,
in its docstring, and in the module docstring, with a source accessor like the other two.
`docs/content/docs/installation.mdx`, which lists what `init` writes, names the third file. Commit
the copies under `docs/src/components/mdx/`.

Closes: B2, B3, B5, C1, C2 (component side), A2, A3, A8 (component side), A10 (component side).

### Step 5. Write the overloads into the MDX
Verify: tests in `tests/test_render.py` render a package with an overloaded function, an overloaded
method, a single-overload function and a plain function, and assert: the overloaded cards carry
`overloads` on `PdxFunction`, on every `PdxParameter` (with `null` where an overload lacks the
parameter) and on `PdxReturns`, with links per overload, and their `definition`, `type` and `value`
are the first overload's; neither `Any` nor the implementation's def line appears; one TOC heading
per function; an overload's docstring text appears nowhere; the single-overload card and the plain
card carry no `overloads` prop. A test renders a module without overloads and compares it to the
output before this change. `uv run fumero generate fumero` leaves `git status` clean under
`docs/content/docs/api`.

Change: in `src/fumero/templates/macros.mdx.jinja`, `render_function` passes `overloads` when
`function.overloads` has two or more entries, and `render_parameters` takes the function so each
parameter row can pass its per-overload values. A template global in `render.py` builds a
parameter's per-overload list by name, and per-overload links with the existing `_links_for`. The
parameter macro's call sites for constructors keep passing nothing, so their output is unchanged.

Closes: B1, B2, B3, B5, B6, B8, B9 (output side), C2, A1, A3, A4, A5, A6, A7, A10.

### Step 6. Document the overload props
Verify: `cd docs && npm run build` passes; on the dev server, the `PdxFunction` page shows an
overloaded example whose picker switches signature, types and return, and hides an overload-only
parameter. With the previous `pdx-components.tsx` (from `main`) dropped into a scratch copy of the
docs app, the overloaded example builds and renders the first overload as a plain card with no
error.

Change: `docs/content/docs/components/pdx-function.mdx`, `pdx-parameter.mdx` and
`pdx-returns.mdx` gain a section on the `overloads` prop and one overloaded example on the
`PdxFunction` page. A note on that page says sites must re-run `fumero init` for the picker.

Closes: B8, A2, A3, A8, A11, A13.

### Step 7. Check the whole and the dependencies
Verify: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run ty check`, and
`cd docs && npm ci && npm run build` all pass on the branch; `git diff main -- pyproject.toml
docs/package.json` shows no added dependency. The PR title for this branch is a `feat:` whose
subject says to re-run `fumero init`, which is what release-please writes as the changelog entry.

Change: none beyond fixes the checks turn up.

Closes: B9, C1, A12, A14.

## Decisions
- 2026-12-19: Commit on the existing `feat/function-overloads` branch, the upper branch of the
  `gh stack` on `chore/sdlight-setup`, not on a new `function-overloads` branch.
- 2026-12-19: With old components, a parameter the first overload does not take is still listed,
  with its prose and no type. Accepted as "first overload as a plain card" (B8, A11).
- 2026-12-19: The "re-run `fumero init`" note lives in the `feat:` PR title that release-please
  turns into the changelog entry. `CHANGELOG.md` is not hand-edited (B9).
- 2026-12-19: `init` writing three files and returning three paths is in scope, and so is
  updating the installation page that lists them (added to Step 4 after its first step review).
- 2026-12-19: If the browser extension is not connected, the browser checks in Steps 4 and 6 go to
  the user, and the step stops until they confirm.
- 2026-12-19: A parameter only the implementation has stays in the model with its prose and is
  hidden for every overload; old components list it. That is what "shown for no overload" means.
- 2026-12-19: A10 is evidenced by regenerating fumero's own reference and a render test on a plain
  module.
- 2026-12-19 (final review): The user's browser confirmations, on the Step 4 test page and on the
  `PdxFunction` docs page, stand as the visual evidence for A2, A3 and A8.
- 2026-12-19 (final review): B9 is met at PR time: when the user asks for the PR, its title is a
  `feat:` that names re-running `fumero init`. Nothing is pushed before that.
- 2026-12-19 (final review): C2 is about cards. A plain card renders no client component and runs
  nothing; the picker's code sitting in a one-route docs app's shared bundle meets the constraint.

## Risks
None open.
