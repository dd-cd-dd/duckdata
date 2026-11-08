The goal of this project is to provide a gold-standard example of a typical data project. Currently we're working on basic extraction using polars. To make sure we're doing

- Lean on the /polars:polars skill when we're dealing with pulling data from external sources
- Use cyclopts for CLI exposure
- The project should be 100% typed. There should be 0 casts, 0 anys, 0 type: ignore. Check code with pyrefly
- Prefer to have verbose types and dense functions rather than helper functions spread out all over the place. Prefer typing.Literal to enums, prefer NamedTuples and TypedDicts to attrs classes, prefer attrs classes to dataclasses. Use python 3.15 typing features.
- Avoid letting nones or nulls creep in where they don't belong

Commit frequently with concise commit messages: a title explaining what, a body with a brief why.
