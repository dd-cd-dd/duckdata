# duckify

The cyclopts API, with each command also a DBOS step.

`Parameter` and `Token` are cyclopts' own, and `App` is cyclopts' `App` plus one method, `step`. The workspace imports `duckify` where it would import `cyclopts`, and its CLIs are unchanged.

`app.step(command)` returns `command` as a DBOS step with the same typed signature, named by its CLI path (for example `dd-scrape bls fetch`):

```python
fetch_bls_step = cli.app.step(bls.fetch)

@DBOS.workflow()
def fetch_bls() -> None:
    fetch_bls_step(db=("oe",))
```

`commands(app, path)` lists every command function under `app` with its CLI path.

Edges:

- Ask the console script's root app: names are relative to the app asked, so `bls.step(fetch)` is named `bls fetch`.
- A step called outside a workflow is a plain call, but still needs `DBOS()` constructed.
- Each `step()` call re-walks the command tree, so hoist steps to module level.
- dbos is imported only inside `step`, so a CLI never imports it.
