---
spec: overloaded-constructors
source_seeds: [overloaded-constructors.md]
---

# Spec: Overloaded constructors

## Intent
A class whose constructor has `@overload`s is documented by the implementation's call, which is
usually typed `Any`, while its overloaded methods already show their overloads. The Constructor
card on a class page should show the constructor's overloads the same way, with the same picker.

## Scope
The Constructor section of a class page, for a class whose `__init__` or `__new__` (whichever the
class's constructor is today) has overloads, from the module or a `.pyi` stub. This covers the
model, the generated MDX, the shipped `PdxConstructor` component, and its page in the docs site.

## Roads not taken
One sensible route: the function picker, applied to the Constructor card, which already has the
same shape as a function card.

## Behavior

**Which classes.** A class is affected when its constructor, as fumero picks it today (`__init__`,
else `__new__`), has at least one overload that griffe reports. Every other class renders exactly as
it does today.

**The band.** The Constructor card's band shows one overload at a time as a call, the way it shows
the constructor today: the class name and the parameters, without the receiver and without a return
type, wrapped by the same 84-column rule. The overloads are in source order, and the first is
selected when the page loads, including in the server-rendered HTML. The implementation's call is
never shown.

**The picker.** With two or more overloads, the same picker as on a function card sits beside the
band's call, labelled `overload N of M`, behaving as it does there (list, closing, scrolling of a
wide line). Each option reads `ClassName(...)` with the parameters that tell that overload apart,
by the same rule as functions. With exactly one overload there is no picker, and the card shows
that overload as a plain call.

**The rows.** Each parameter row shows the selected overload's type and default; a parameter the
selected overload does not take is not shown, and the rule between rows closes over it. The rows
listed are the implementation's parameters in its order, then any parameter some overload takes
that the implementation does not, in first-appearance order; one only the implementation has is
shown for no overload.

**The prose.** Each row's description comes from the same places as today, in the same precedence:
the class docstring's `Args:`, a dataclass `Attributes:` entry of the same name, and the
constructor's own docstring. This applies to parameters only an overload takes as well. A docstring
on an individual overload is ignored.

**When the section appears.** The Constructor section is shown when any overload takes a
parameter. While an overload that takes none is selected, the card shows its call, such as
`Client()`, and no rows.

**Existing sites.** `definition` and each row's `type` and `value` carry the first overload's, so a
copy of the components without overload support on `PdxConstructor` shows the first overload as a
plain card, with no picker and no error. A parameter the first overload does not take is still
listed there, with its prose and no type.

**What changes for existing users.** The function-overloads feature doc records that an overloaded
`__init__` or `__new__` is read from its implementation and that a class page is unchanged. That
changes: for a class with an overloaded constructor, `Class.definition` and the constructor's
parameter types become the first overload's, `Class.constructor.overloads` is filled, and its class
page gains the picker once the site re-runs `fumero init`. Classes without an overloaded
constructor are unaffected. The changelog entry says to re-run `fumero init`.

**Parameters no overload takes, everywhere.** For any overloaded function, method or constructor, a
parameter that no overload takes, such as a catch-all `*args` or `**options` behind the overloads, is
left out of its parameter list and its page, with one overload or several. A caller cannot pass it
whichever overload they read. This changes what the function-overloads feature doc records, that
such a parameter stays in the list and is hidden by the picker: it is no longer in
`docstring.parameters`, no longer written into the MDX, and so no longer listed by older
components, nor under a function or constructor with a single overload. Functions, methods and
constructors without overloads are unaffected.

## Constraints
- No new dependencies, Python or npm.
- A class whose constructor is not overloaded renders no client component, and its generated MDX
  is byte-identical to what fumero writes today.

## Non-goals
- Overloaded functions and methods, which the function-overloads feature already covers, are not
  otherwise changed: only the parameters no overload takes are left out, as Behavior says.
- Linking to or remembering a selected overload. Seeded as
  `docs/sdlight/seeds/overload-deep-links.md`.
- A constructor inherited from a base class: fumero's choice of which constructor to document is
  unchanged.

## Acceptance criteria
1. A class with two overloaded `__init__`s and an implementation typed `Any` generates a
   Constructor card whose first-rendered call and row types are the first overload's, with no
   `Any` from the implementation and no `self`.
2. Choosing the second overload shows its call, its parameter types and defaults, and their type
   links.
3. A parameter only the second overload takes is absent while the first is selected and present,
   with its type and its description from the class docstring, while the second is selected, with
   no empty row or doubled rule.
4. Picker labels name the class and the parameters that tell each overload apart.
5. A constructor with exactly one overload renders as a plain Constructor card showing that
   overload's call, with no picker.
6. An overloaded `__new__`, on a class without `__init__`, is rendered the same way.
7. Constructor overloads declared in a `.pyi` stub are rendered the same way.
8. A class whose overloads are `Client()` and `Client(host: str)` shows the Constructor section;
   with `Client()` selected the card shows that call and no rows.
9. A dataclass field's `Attributes:` description still reaches its constructor row when the class
   has no overloads, and parameter descriptions follow today's precedence when it does.
10. Fumero's own reference, and any class without an overloaded constructor, produce output
    byte-identical to before this change, with no client component on those cards.
11. The generated MDX for an overloaded constructor renders with the components from before this
    change, showing the first overload with no picker and no error.
12. `uv run pytest`, `ruff check`, `ruff format --check`, `ty check` and the docs build pass, with
    tests in the matching `tests/test_*.py` covering criteria 1, 3, 4, 5, 6, 7, 8, 9 and 10.
13. The `PdxConstructor` page in the docs site describes the `overloads` prop and shows an
    overloaded example with a working picker.
14. No new entries in `pyproject.toml` dependencies or `docs/package.json`.
15. An overloaded function, method or constructor whose implementation takes a parameter no
    overload takes, with one overload or several, does not list it in its parameters or on its
    page.

## Open questions
None.
