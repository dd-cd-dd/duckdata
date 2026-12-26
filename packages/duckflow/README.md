# duckflow

A [DBOS](https://docs.dbos.dev) worker that takes workflows off one queue, `duckflow`, and runs them one at a time.
Each step's result is recorded in schema `dbos` of the lake's catalog database, so a worker started again after a
crash carries on after the last step recorded.

| Workflow | What it does |
|---|---|
| `check` | Proves the worker runs: returns 1 |
| `update_bls` | Asks BLS which files of one dataset (`oews`, `ces`, `sae` or `qcew`) the lake lacks. If any, lands them in `lake.raw` and publishes the lake to Cloudflare. Returns their names |
| `migrate` | Asks which files of `incubator/` the lake lacks. If any, applies them. Returns their names |

## Run the worker

From the repo root, on a lake already migrated (`just migrate`):

```sh
uv run --env-file .env duckflow
```

It runs until Ctrl-C, which cuts a running step short; the next start runs that step again. Run only one worker: a
second would start the first's running step again beside it.

`update_bls` also needs `CLOUDFLARE_API_TOKEN`, in `.env` or the shell, and the dataset's raw files on this machine
(`just pull raw bls ces`).

`migrate` works only on the machine whose `duckdata/incubator.duckdb` records the lake's migrations. It reads the SQL
files afresh, so a new one needs no restart; changed Python does. The worker itself needs schema `dbos`, so a new lake,
or a dbos upgrade that comes with a migration, still takes `just migrate` with the worker stopped.

## Start a workflow

Enqueue it with SQL on the catalog database. An argument is JSON, and the call returns the workflow's id:

```sql
select dbos.enqueue_workflow('update_bls', 'duckflow', array['"ces"'::json]);

select s.status, o.output, o.error
from dbos.workflow_status s left join dbos.workflow_output o using (workflow_uuid)
where s.workflow_uuid = '<id>';
```

`migrate` takes no argument: `select dbos.enqueue_workflow('migrate', 'duckflow')`.

While `update_bls` runs, nothing else may scrape or build that dataset, or publish from this checkout. While `migrate`
runs, nothing else may write to the lake.

## After a failure

A step that raises ends the workflow with status `ERROR`, and no later step runs. Fix what `error` says (the
worker's log has the details) and enqueue the workflow again. If `update_bls` then returns `[]`, run
`just publish-lake`: what landed before it may not be published yet.

A migration that fails, or is cut short by stopping the worker, keeps the statements it had run but is not recorded, so
the next `migrate` runs that file again from its top. Undo those statements first, and do not stop the worker during a
`migrate`: the next start runs it again by itself.
