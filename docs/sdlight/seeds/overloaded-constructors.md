---
seed: overloaded-constructors
created: 2026-12-19
related: [overload-deep-links]
---

Overloaded constructors: a class whose `__init__` or `__new__` has `@overload`s should get the same overload picker that the function-overloads feature gives functions, in both the class's definition line and the constructor parameters (`PdxConstructor`), instead of showing the implementation's signature.
