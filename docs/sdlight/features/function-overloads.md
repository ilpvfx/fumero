---
feature: function-overloads
---

# Feature: Function overloads

## Summary
A function or method with `@overload` signatures is documented by its overloads rather than by its
implementation. Its card shows one overload at a time, with a picker beside the signature to choose
which, and the types on the card follow the choice.

## Behavior

**Which functions.** Any module-level function or method that griffe reports overloads for, whether
they are written in the module or in a `.pyi` stub beside it. A function without overloads is read
and written exactly as before.

**What is read.** Each overload becomes an `Overload` in the model, in source order: its wrapped
`def` line (receiver dropped), its parameters with their own annotations and defaults, its return
type, and a label. A docstring written on an overload is never read.

The function itself is then shown as its first overload: `Function.definition`, each parameter's
type and default, and the return type are the first overload's. The description, examples,
callouts, Raises, and the prose of every parameter and of the return stay the implementation's.

The parameter list is the implementation's parameters in its order, then any parameter some
overload takes that the implementation does not, in the order they first appear. A parameter the
first overload does not take keeps its prose and has no type. The returns section is kept when the
docstring describes a return or any overload annotates a return other than `None`.

**Labels.** A parameter tells overloads apart when they annotate it differently or not all of them
take it. Each overload's label is `name(...)` listing the distinguishing parameters it takes, as
`name: type`. An overload that takes none of them, and overloads that differ only in what they
return, are labelled with all of their parameters.

**What is written.** With two or more overloads, the MDX passes `overloads` to `PdxFunction` (each
overload's definition, label and type links), to every `PdxParameter` of the card (each overload's
type, default and links, or `null` where that overload does not take the parameter), and to
`PdxReturns` (each overload's return type and links). `definition`, `type` and `value` hold the
first overload's. With one overload the card is a plain card showing it, with no `overloads` prop.
One table of contents entry and one anchor per function, as before, and the source block, when
asked for, is the implementation's.

**What a reader sees.** The signature band shows the selected overload, the first when the page
loads, server-rendered. To the right of the signature sits a row of numbered buttons, one per
overload, with the selected one highlighted; each button's tooltip and accessible name is its
label. Nothing opens over the card. A signature line wider than the space left of the buttons
scrolls sideways inside the band. Choosing an overload swaps the
signature, each row's type and default, and the return type; a row whose parameter the chosen
overload does not take is left out, with the rules between the remaining rows intact.

**Older components.** A site that has not re-run `fumero init` ignores the `overloads` props and
shows the first overload as a plain card. A parameter the first overload does not take, and one only
the implementation has, are still listed there, with their prose and no type.

**Constructors.** An overloaded `__init__` or `__new__` is read from its implementation, and a class
page is unchanged.

## Interfaces
- `fumero.model.Overload`: `definition`, `label`, `parameters`, `returns`.
- `fumero.model.Function.overloads`: the overloads in source order, empty for a function without
  them.
- `fumero init` writes a third file, `pdx-overloads.tsx`, next to `pdx-components.tsx`, which
  imports it. It is a client component and needs registering nowhere. `fumero.component.init`
  returns three paths, and `fumero.component.overloads_source()` returns the file's source.
- Component props: `PdxFunction` `overloads: { definition, label, links? }[]`; `PdxParameter`
  `overloads: ({ type?, value?, links? } | null)[]`; `PdxReturns` `overloads: { type?, links? }[]`.
  Documented on the components pages of the docs site.

## Boundaries
- Overloaded constructors on a class page are not shown by overload.
- A docstring on an individual overload is not shown anywhere.
- The selected overload is not remembered across page loads and cannot be linked to.
- The picker's code is part of the docs app's shared bundle, so pages without overloads download it,
  though no card renders it there.

## Dependencies
- griffe's overload support, including stubs merged into the module.
- The existing definition wrapping, annotation shortening and type linking, which overloads reuse.
- React, fumadocs-ui and lucide-react in the docs app, already required by the other components.
