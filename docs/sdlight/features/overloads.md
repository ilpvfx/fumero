---
feature: overloads
---

# Feature: Overloads

## Summary
A function, method or constructor with `@overload` signatures is documented by its overloads
rather than by its implementation. Its card shows one overload at a time, with a picker beside the
signature or call to choose which, and the types on the card follow the choice.

## Behavior

**Which ones.** Any module-level function or method that griffe reports overloads for, and any
class whose constructor, as fumero picks it (`__init__`, else `__new__`, from the class's own
members), has overloads. The overloads may be written in the module or in a `.pyi` stub beside it.
A function or class without overloads is read and written exactly as before, including which
docstring sections a constructor's prose comes from.

**What is read.** Each overload becomes an `Overload` in the model, in source order: its
definition, its parameters with their own annotations and defaults, its return type, and a label.
For a function the definition is its wrapped `def` line, receiver dropped. For a constructor it is
the call, the class name and the parameters without the receiver and without a return type,
wrapped at 84 columns, and `returns` is `None`. A docstring written on an overload is never read.

The function is then shown as its first overload: `Function.definition`, each parameter's type and
default, and the return type are the first overload's. For a constructor, `Class.definition` is the
first overload's call, while `Class.constructor.definition` stays the implementation's `def` line.
The description, examples, callouts, Raises, and the prose of every parameter and of the return
stay the implementation's.

**Parameters.** The parameter list is the implementation's parameters in its order, then any
parameter some overload takes that the implementation does not, in the order they first appear. A
parameter no overload takes, such as a catch-all `*args` or `**options`, is left out, with one
overload or several. A parameter the first overload does not take keeps its prose and has no type.
The returns section is kept when the docstring describes a return or any overload annotates a
return other than `None`.

**Constructor prose.** A constructor row's description is the constructor's own `Args:` entry, else
the class docstring's, else a dataclass `Attributes:` entry of the same name. For a parameter the
implementation does not take, the class docstring is read directly, across all its parameter
sections; for the rest it is read as before, so a class with `Args:` followed by
`Other Parameters:` or `Keyword Args:` takes the later section's prose only.

**Labels.** A parameter tells overloads apart when they annotate it differently or not all of them
take it. Each overload's label is `name(...)`, the function or class name, listing the
distinguishing parameters it takes, as `name: type`. An overload that takes none of them, and
overloads that differ only in what they return, are labelled with all of their parameters.

**What is written.** With two or more overloads, the MDX passes `overloads` (each overload's
definition, label and type links) to `PdxFunction`, or to `PdxConstructor` together with `name`,
the class name. Every `PdxParameter` of the card gets `overloads` (each overload's type, default and
links, or `null` where that overload does not take the parameter), and a function's `PdxReturns`
gets each overload's return type and links. `definition`, `type` and `value` hold the first
overload's. With one overload the card is a plain card showing it, with no `overloads` or `name`
prop. A function keeps one table of contents entry and one anchor, and its source block, when asked
for, is the implementation's. A class's Constructor section is written when the constructor has
parameters left, so one whose overloads take none has no section.

**What a reader sees.** The band shows the selected overload, the first when the page loads,
server-rendered. To the right of it sits a row of numbered buttons, one per overload, with the
selected one highlighted; each button's tooltip and accessible name is its label. Nothing opens
over the card. A line wider than the space left of the buttons scrolls sideways inside the band. Choosing an overload swaps the signature or call, each
row's type and default, and the return type; a row whose parameter the chosen overload does not
take is left out, with the rules between the remaining rows intact. A constructor overload that
takes nothing shows its call with no rows and no empty body.

**Older components.** A site that has not re-run `fumero init` ignores the `overloads` and `name`
props and shows the first overload as a plain card. A parameter the first overload does not take is
still listed there, with its prose and no type.

## Interfaces
- `fumero.model.Overload`: `definition`, `label`, `parameters`, `returns`.
- `fumero.model.Function.overloads`: the overloads in source order, empty for a function without
  them. A class's are on `Class.constructor.overloads`.
- `fumero init` writes a third file, `pdx-overloads.tsx`, next to `pdx-components.tsx`, which
  imports it. It is a client component and needs registering nowhere. `fumero.component.init`
  returns three paths, and `fumero.component.overloads_source()` returns the file's source.
- Component props: `PdxFunction` and `PdxConstructor` `overloads: { definition, label, links? }[]`,
  and `PdxConstructor` `name: string`; `PdxParameter`
  `overloads: ({ type?, value?, links? } | null)[]`; `PdxReturns` `overloads: { type?, links? }[]`.
  Documented on the components pages of the docs site.

## Boundaries
- A docstring on an individual overload is not shown anywhere.
- A constructor inherited from a base class is not read; fumero's choice of constructor is
  unchanged.
- The selected overload is not remembered across page loads and cannot be linked to.
- A class docstring's `Args:` prose is still lost when an `Other Parameters:` or `Keyword Args:`
  section follows it, for parameters the implementation takes.
- The picker's code is part of the docs app's shared bundle, so pages without overloads download it,
  though no card renders it there.

## Dependencies
- griffe's overload support, including stubs merged into the module.
- The existing definition wrapping, annotation shortening and type linking, which overloads reuse.
- React, fumadocs-ui and lucide-react in the docs app, already required by the other components.
