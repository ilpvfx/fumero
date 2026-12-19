---
generated: 2026-12-20
phase: released
source: derived from docs/sdlight/features/*.md. Only phase is hand-set.
---

# Project: fumero

## What this is
Fumero reads an importable Python module with griffe and writes a Fumadocs API reference: one MDX
page per module and per class, alongside the React components that render them.

## Feature map
Features shipped before sdlight was adopted have no feature docs.
- Function overloads: an overloaded function or method is documented by its `@overload`
  signatures, one at a time, with a picker beside the signature that the card's types follow. See
  [features/function-overloads.md](features/function-overloads.md).
- Overloaded constructors: a class whose `__init__` or `__new__` is overloaded shows its
  Constructor card one call at a time, with the same picker, and the rows follow it. See
  [features/overloaded-constructors.md](features/overloaded-constructors.md).

## Architecture at a glance
`parse.py` reads the module with griffe into the types in `model.py`. `render.py` turns those into
MDX through the Jinja templates in `templates/`, with `link.py` resolving cross-references between
pages. The React components in `assets/` render the MDX in a Fumadocs site; they render on the
server, except the overload picker in `pdx-overloads.tsx`, the one client component. `tools/` is
the CLI that ties it together. The docs site in `docs/` renders fumero's own reference.

## Open threads
None.
