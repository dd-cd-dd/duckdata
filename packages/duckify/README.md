# duckify

The cyclopts API, whose decorators return each command as a DBOS step if dbos is installed.

`Parameter` and `Token` are cyclopts' own, and `App` is cyclopts' `App` with `command` and `default` overridden. The workspace imports `duckify` where it would import `cyclopts`, and its CLIs are unchanged.

Importing duckify checks once whether dbos is importable (the `dbos` extra: `duckify[dbos]`). If it is, `@app.command` and `@app.default`, bare or called (`@app.command(name="scrape")`), wrap each function as a DBOS step named `<module>.<qualname>`, register that step with cyclopts, and return it with the function's typed signature. A workflow calls a command as imported:

```python
from dbos import DBOS
from dd_flock import publish

@DBOS.workflow()
def nightly() -> None:
    publish()  # recorded as step dd_flock.publish
```

`step` sets the options of `DBOS.step`. Its type is `duckify.StepOptions`, DBOS's own `StepOptions` closed to other keys; annotate options that commands share with it:

```python
@app.command(name="scrape", step={"retries_allowed": True, "max_attempts": 5})
def scrape(source: str) -> list[str]: ...
```

Called anywhere else, by the CLI, a test or a script, a step is a plain call: it needs no `DBOS()` and no database, and its options do nothing. Without dbos, both decorators are cyclopts' own and return the function they were given.

A command that is a method takes the decorator `step` where it is defined, and its object registers the bound method. Its step is named `<str(object)>.<method>` at each call, so two objects of one class are two steps:

```python
from dd_scrape._dataset import Flags
from dd_scrape.bls import CE

@DBOS.workflow()
def scrape_ces() -> None:
    CE.scrape(flags=Flags(if_changed=True))  # recorded as step bls.ces.scrape
```

Edges:

- `App` wraps only plain functions. Sub-apps (`app.command(sub)`), import paths (`app.command("mod:fn")`) and bound methods pass through, and a function DBOS already decorated stays as it is. Giving `step` for a sub-app or a decorated function raises `TypeError`.
- A step's name is where its code lives, so moving or renaming a command renames its step (a method's is its object's `str`, whatever the module), and a pending workflow recorded under the old name will not replay, unless `step={"name": ...}` keeps that name. A module run as `python -m` names its steps `__main__.<qualname>`.
- A decorated name holds the step, not the function, which is `scrape.__wrapped__`.
- Inside a workflow, DBOS pickles a step's arguments and result, so a command called there must take, return and raise what pickles.
- A step fails only by raising. An exit status returned is a success, and `sys.exit` is not recorded at all, so a command raises, and the script around the app turns that into a status (`dd_scrape.cli.main`).
- Importing dbos adds about 0.35 s to every CLI's start while it is installed.
