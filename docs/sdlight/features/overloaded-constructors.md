---
feature: overloaded-constructors
---

# Feature: Overloaded constructors

## Summary
A class whose `__init__` or `__new__` has `@overload` signatures shows its Constructor card by
overload. The card's band is one overload's call at a time, a picker beside it chooses which, and
the parameter rows follow the choice.

## Behavior

**Which classes.** A class whose constructor, as fumero picks it (`__init__`, else `__new__`, from
the class's own members), has at least one overload that griffe reports, written in the module or
in a `.pyi` stub. Every other class is read and written exactly as before, including which
docstring sections the rows' prose comes from.

**What is read.** Each overload becomes an `Overload` on `Class.constructor.overloads`, in source
order. Its `definition` is the call, the class name and the parameters without the receiver and
without a return type, wrapped at 84 columns; its `returns` is `None`. Labels follow the function
rule, as `ClassName(...)`. `Class.definition` is the first overload's call, and each constructor
parameter's type and default are the first overload's. `Class.constructor.definition` stays the
implementation's `def` line. A docstring on an individual overload is never read.

**The rows.** The constructor's parameters are the implementation's in its order, then any some
overload takes that the implementation does not, in the order they first appear. A parameter the
first overload does not take keeps its prose and has no type.

**The prose.** A row's description is the constructor's own `Args:` entry, else the class
docstring's, else a dataclass `Attributes:` entry of the same name. For a parameter the
implementation does not take, the class docstring is read directly, across all its parameter
sections; for the rest it is read as before, so a class with `Args:` followed by
`Other Parameters:` or `Keyword Args:` takes the later section's prose only.

**Parameters no overload takes.** For any overloaded function, method or constructor, with one
overload or several, a parameter only the implementation has, such as a catch-all `*args` or
`**options`, is left out of `docstring.parameters` and of the page. A constructor whose overloads
take no parameters therefore has no Constructor section.

**What is written.** The Constructor section is written when the constructor has parameters left.
With two or more overloads, `PdxConstructor` gets `name` (the class name) and `overloads` (each
call, label and type links), and every row gets `overloads` (each overload's type, default and
links, or `null`). `definition`, `type` and `value` hold the first overload's. With one overload
the card is a plain card showing that call, with no `name` or `overloads`.

**What a reader sees.** The band shows the selected overload's call, the first on load,
server-rendered, with the same `overload N of M` picker as a function card beside it. Choosing an
overload swaps the call and each row's type and default, and leaves out rows that overload does not
take. An overload that takes nothing shows its call with no rows and no empty body.

**Older components.** A site that has not re-run `fumero init` ignores the new props and shows the
first call as a plain card. A parameter the first overload does not take is listed there with its
prose and no type.

## Interfaces
- `fumero.model.Class.constructor.overloads`: the constructor's overloads, each an `Overload` whose
  `definition` is the call and whose `returns` is `None`.
- `PdxConstructor` props `name?: string` and
  `overloads?: { definition, label, links? }[]`, documented on the PdxConstructor page of the docs
  site. The picker is the existing `pdx-overloads.tsx`; no new file.

## Boundaries
- A constructor inherited from a base class is not read; fumero's choice of constructor is
  unchanged.
- The selected overload is not remembered across page loads and cannot be linked to.
- A class docstring's `Args:` prose is still lost when an `Other Parameters:` or `Keyword Args:`
  section follows it, for parameters the implementation takes.

## Dependencies
- Function overloads: the `Overload` model, the label rule, `pdx-overloads.tsx` and the row
  `overloads` prop.
- griffe's overload support, including stubs merged into the module.
