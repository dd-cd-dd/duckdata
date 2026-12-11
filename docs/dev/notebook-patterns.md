# Notebook patterns: the JupyterLite site at `https://notebook.mallard.fish`

How the notebook site is built, served and kept consistent for visitors. Same key as the other files: **Used** is
in the code today, **Rejected** was investigated and dropped, **Not done** is known and deliberately left. The site
is JupyterLite (`jupyterlite-core` and `jupyterlite-pyodide-kernel` 0.8.8): Jupyter with a Pyodide kernel, all in
the visitor's browser. `scripts/publish-notebooks.sh` builds `jupyterlite/` (the lite dir) and `notebooks/` into
`notebook-site/` and deploys it; the site reads the lake cross-origin ([lake-patterns.md](lake-patterns.md#publishing)).

## Hosting

| Pattern | Status | Why, and what was observed |
|---|---|---|
| A direct-upload Pages project of its own, `duckdata-notebook`, on its own subdomain: one of the five `infra/modules/pages_site` instances in `infra/main.tf` (the landing page, the lake, the console and the docs are the others) | Used | A notebook publish can never touch the lake's deployment, and notebook code stays off the origins of the lake, the console and the landing page. Publishing needs neither the lake nor Postgres; wrangler uploads only what changed (16 of 529 files on the first publish with notebooks), and new content was served at the first request after the script exited |
| A second rule in the zone's cache ruleset: the notebook and console hosts cache-eligible, browser and edge TTL respecting the origin | Used | The zone's Browser Cache TTL (14400 s, read from the zone's settings) replaces Pages' `max-age=0, must-revalidate` on every file Cloudflare caches by default (measured on another Pages domain of the account: `favicon.ico` came back `max-age=14400`), and JupyterLite loads scripts by unhashed name (`config-utils.js`, `bootstrap.js`), so a returning browser would run 4-hour-old code after a republish. With the rule every 200 carries Pages' own header and is revalidated on each request. A zone has one ruleset per phase, so it is a second rule, not a resource. The console is listed with the notebook though Vite hashes all its asset names, so that a file later added under a plain name does not go stale; the landing page is not, being HTML only, which is not cached by default |
| `_headers` on the notebook project instead of the rule | Rejected | `_headers` cannot stop the zone's Browser Cache TTL rewriting the header; the `max-age=0` seen locally holds only in `wrangler pages dev` |
| `jupyterlite/404.html`, copied in by the script | Used | Without it Pages answers a missing path with `index.html` and a 200; with it, a 404 with `no-store` |
| `jupyterlite/index.html` replacing the built root page: keeps the empty `jupyter-config-data` script and redirects to `lab/?path=welcome.ipynb` | Used | JupyterLite's root page can only send a visitor to an app, so a first visit showed the Launcher. Every app page fetches the root `index.html` to read its config script, so that script must stay. The script fails the build if `welcome.ipynb` is missing; renaming it means editing `index.html` and the script together |
| A `_redirects` line on `/` | Rejected | Pages answers `/index.html` with a 308 to `/`, so every app page's config fetch would follow the redirect into Lab's HTML |
| COOP/COEP headers | Not done | The kernel runs without them (`crossOriginIsolated` false, through JupyterLite's service worker); tested with them too, the same notebook ran: optional |

## Build

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Exact pins in the root `dev` group: `jupyterlite-core[contents]==0.8.8`, `jupyterlite-pyodide-kernel[lock]==0.8.8`, `pyodide-py==314.0.8` | Used | A kernel release hard-codes its Pyodide (0.8.8: Pyodide 314.0.8, so CPython 3.14.2, duckdb 1.5.1 and polars 1.33.1 in the browser): an upgrade is a decision, not a side effect of `uv lock --upgrade`. `[contents]` is jupyter-server, without which a build with notebooks raises `jupyter-server is not installed`. `[lock]` is what the build needs to write the site's `pyodide-lock.json` ("Lake access" below). `pyodide-py` and `types-tzdata` are there only for pyrefly |
| Pyodide and its wheels loaded from jsDelivr at every kernel start | Used | The site stays about 20 MB. One cold kernel start fetched 20 files, 10.2 MB, from `cdn.jsdelivr.net` and 3 small ones from PyPI for `comm`; since the site has its own lock, `comm` ships in the site and PyPI is not contacted |
| Self-hosting the Pyodide runtime (`--pyodide`) | Not done | It builds, but the large wheels (polars 18 MB, duckdb 8.7 MB) would still come from jsDelivr |
| `no_sourcemaps` | Used | 512 files and 20.3 MB against 792 files and 70.4 MB (281 `.map` files) for the blank site |
| All six apps (`apps` unset) | Used | Listing four (`lab`, `repl`, `notebooks`, `tree`) saved about 0.65 MB and broke the file list: opening a file from `/tree/` went to `/edit`, a 404 |
| Each build from nothing (`notebook-site/`, `jupyterlite/.cache`, `.jupyterlite.doit.db` removed first) | Used | A build is incremental and never deletes: a removed notebook stayed in the output |
| Config read from `jupyterlite/` only (`--LiteBuildApp.config_file_paths=jupyterlite`) | Used | By default the build also reads the cwd and the Jupyter config dirs: a stray `apps: ["lab"]` there built 471 files, exit 0. `JUPYTER_NO_CONFIG=1` covers only the Jupyter dirs and `--LiteApp.config_file_paths` is silently ignored: both rejected |
| The script checks that its config reached the output | Used | The build fails open, each measured at exit 0: an unparsable `jupyter-lite.json` is skipped, an unparsable `jupyter_lite_config.json` only logs an error, a mistyped key (`content`) is a warning and builds a site with no files, a missing `overrides.json` or a mistyped plugin id in it is nothing. Checked: no `.map`, `contentsStorageName` present, `autosave` false under its plugin id, each `notebooks/*.ipynb` byte-identical in `files/` and listed in `api/contents/all.json` (unlisted, Lab says it does not exist), and the Pages limits (25 MiB a file, 20,000 files) |
| A deploy refuses a `notebooks/` that differs from HEAD (`git status --porcelain --ignored`) | Used | The directory is published whole: an untracked `data.csv`, `README.md` and `sub/inner.ipynb` all reached the site. `--build-only` skips the check |
| `just notebooks-dev` serving with `wrangler pages dev`, not `jupyter lite serve` | Used | `404.html` and Pages' 308s (`/lab/index.html` -> `/lab/`) behave as published |

## Visitors' saved copies

A notebook a visitor saves lives in their browser (IndexedDB) and from then on shadows the published file of the
same name, whatever is republished.

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Autosave off (`jupyterlite/overrides.json`) | Used | With autosave a copy was saved 140 s after a visitor merely ran a cell, so every later republish was invisible to them; without it none after the same 140 s. Only an explicit save makes a copy now, and renaming or deleting that copy shows the published notebook again. Lab asks before closing a tab with unsaved changes |
| `contentsStorageName` (`notebook.mallard.fish contents v1` in `jupyter-lite.json`) as the one lever on our side | Used | A new name shows every visitor the published files again and makes everything they saved or created unreachable (it stays in the old database, which no UI reads); switching back restores it. Change it only when a republished notebook must reach visitors who saved a copy |
| Keeping autosave and changing the storage name on every republish | Rejected | Every republish would hide every visitor's own files |

## Lake access

| Pattern | Status | Why, and what was observed |
|---|---|---|
| `import duckdb` and `import polars` with no configuration | Used | Both are in the Pyodide distribution (duckdb 1.5.1, polars 1.33.1) and load on first import; polars is an 18.2 MB download |
| The kernel's own duckdb reading the lake | Rejected | No `httpfs` or `ducklake` build exists for its platform (`wasm_eh_pyodide`), and 1.5.1 refuses the catalog DuckDB 2.0.1 writes (`version number 999`) |
| `ddb_notebook_host.Lake`: duckdb-wasm's blocking build inside the kernel's worker, results to polars as Arrow IPC | Used | The console's DuckDB (`DUCKDB_WASM_VERSION` must match `apps/dd-console/package.json`), so `httpfs` and `ducklake` attach the lake as they do there. On production, cold: connect 3.6 s, a first query of `ces.annual` 2.8 s, a later query 0.5 s. Connecting downloads about 9 MB (wasm 6.45 MB, extensions about 2.5 MB). A result is held whole in the tab's memory |
| The engine's JS imported from jsDelivr (`.../duckdb-browser-blocking.mjs/+esm`) | Used | No JS build step and nothing but one Python module in the wheel (3.7 kB). The wasm (33.75 MB) is over the Pages file limit and comes from jsDelivr either way |
| Bundling the engine's JS into the wheel | Not done | Worked in a trial (one 798 kB file), but adds a node build before `uv build` for a host the wasm already depends on |
| The wheel built by `uv build --package ddb-notebook-host` and listed in the site's `pyodide-lock.json` by `PyodideLockAddon` (`wheels` in `jupyter_lite_config.json`) | Used | `from ddb_notebook_host import Lake` then loads the wheel, polars and tzdata with no `%pip install`. The package declares `requires-python >=3.14`: with `>=3.15` the lock step fails. A missing wheel only warns and the build exits 0, so the script checks the lock names the package |
| The wheel directory as a CLI flag (`--pyodide-lock-wheels`) | Rejected | It logged a TraitError, exited 0 and built a site with no lock |

## Notebooks

| Pattern | Status | Why, and what was observed |
|---|---|---|
| Committed with no outputs or execution counts | Used | Nothing enforces it: neither ruff nor pyrefly checks, and the script publishes the file as it is |
| The full `language_info` the kernel reports, and kernelspec `python` | Used | With only `{"name": "python"}` Lab fills the rest in on connect, so the notebook opened marked unsaved and offered Save on close, which would make the shadowing copy above. Kernelspec `python` starts in Lab and Notebook 7 with no kernel dialog |
| ruff targets `py314` for `notebooks/**`; pyrefly and ruff run on notebooks in `just check` | Used | The kernel is CPython 3.14.2 while the repo targets 3.15: 3.15-only syntax in a notebook is a ruff error. pyrefly checks against the workspace's duckdb and polars, newer than the kernel's 1.5.1 and 1.33.1, so a notebook uses only APIs in both |
| Notebook names in ASCII, at the top of `notebooks/` | Used | `all.json` escapes other characters, so the script reports such a notebook missing; notebooks in subdirectories are published but not checked |
