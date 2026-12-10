# duckify

The cyclopts API, whose decorators return each command as a DBOS step if dbos is installed.

`Parameter` and `Token` are cyclopts' own, and `App` is cyclopts' `App` with `command` and `default` overridden. The workspace imports `duckify` where it would import `cyclopts`, and its CLIs are unchanged.

Importing duckify checks once whether dbos is importable (the `dbos` extra: `duckify[dbos]`). If it is, `@app.command` and `@app.default`, bare or called (`@app.command(name="fetch")`), wrap each function as a DBOS step named `<module>.<qualname>`, register that step with cyclopts, and return it with the function's typed signature. A workflow calls a command as imported:

```python
from dbos import DBOS
from dd_scrape.bls import fetch

@DBOS.workflow()
def fetch_oews() -> None:
    fetch(db=("oe",))  # recorded as step dd_scrape.bls.fetch
```

Called anywhere else, by the CLI, a test or a script, a step is a plain call: it needs no `DBOS()` and no database. Without dbos, both decorators are cyclopts' own and return the function they were given.

Edges:

- Only plain functions are wrapped. Sub-apps (`app.command(sub)`), import paths (`app.command("mod:fn")`) and cyclopts' own bound methods pass through, and a function DBOS already decorated stays as it is.
- A step's name is where its code lives, so moving or renaming a command renames its step, and a pending workflow recorded under the old name will not replay. A module run as `python -m` names its steps `__main__.<qualname>`.
- The decorated name is the step, not the function: `fetch is` the original is false, and `fetch.__wrapped__` is the original.
- Inside a workflow, DBOS pickles a step's arguments and result, so a command called there must take and return what pickles.
- Importing dbos adds about 0.35 s to every CLI's start while it is installed.
