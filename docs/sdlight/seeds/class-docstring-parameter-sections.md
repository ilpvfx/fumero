---
seed: class-docstring-parameter-sections
created: 2026-12-20
---

Class docstring parameter sections: when a class docstring has `Args:` followed by `Other Parameters:` or `Keyword Args:`, only the last section's prose reaches the constructor's rows, so the `Args:` descriptions are silently dropped. Merging every parameter section would fix it, but it changes the output of existing classes.
