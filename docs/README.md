# duckdata

| Link | What it is |
| --- | --- |
| [mallard.fish](https://mallard.fish) | Landing page |
| [docs.mallard.fish](https://docs.mallard.fish) | These docs |
| [console.mallard.fish](https://console.mallard.fish) | Lake console: SQL over the lake in the browser |
| [notebook.mallard.fish](https://notebook.mallard.fish) | JupyterLite notebooks over the lake |
| [lake.mallard.fish/catalog.duckdb](https://lake.mallard.fish/catalog.duckdb) | The lake: `attach 'ducklake:https://lake.mallard.fish/catalog.duckdb' as duckdata (read_only)` |
| [Architecture](dev/ARCHITECTURE.md) | Source -> cache -> raw -> data, the `dd_*` lineage columns, units and landings |
| [Extraction patterns](dev/extraction-patterns.md) | Finding, downloading and landing source files: used and rejected |
| [Lake patterns](dev/lake-patterns.md) | Talking to DuckLake: used and rejected, with measurements |
| [Clean-table patterns](dev/clean-table-patterns.md) | Raw to analysis-ready tables: used and rejected |
| [Notebook patterns](dev/notebook-patterns.md) | Building and serving the JupyterLite site |
| [Concurrency](dev/concurrency.md) | How loads stay atomic without our own coordination |
| [Scrape and build runbook](dev/scrape-and-build-runbook.md) | Bringing datasets up to date: `just scrape`, `just build`, `just pull`, and checking the result |
| [Sourcing: BLS](sourcing/bls/README.md) | Extracting OEWS, CES, QCEW and SAE from the Bureau of Labor Statistics |
| [Sourcing: CFPB](sourcing/cfpb/README.md) | Researched, not collected: the Consumer Complaint Database |
| [Sourcing: DOJ](sourcing/doj/README.md) | Researched, not collected: the FARA foreign agent filings |
| [Sourcing: Electoral Commission](sourcing/ukec/README.md) | Extracting the political finance database: UK donations, loans, spending and accounts |
| [Sourcing: EU](sourcing/eu/README.md) | Researched, not collected: the Transparency Register of lobbyists |
| [Sourcing: Fannie Mae](sourcing/fanniemae/README.md) | Extracting the Single-Family Loan Performance files |
| [Sourcing: FEC](sourcing/fec/README.md) | Researched, not collected: US campaign finance |
| [Sourcing: FFIEC](sourcing/ffiec/README.md) | Extracting HMDA from the CFPB-run FFIEC platform |
| [Sourcing: FHFA](sourcing/fhfa/README.md) | Researched, not collected: the House Price Index files FRED lacks |
| [Sourcing: FRED](sourcing/fred/README.md) | Extracting the FRED catalog and series |
| [Sourcing: GLEIF](sourcing/gleif/README.md) | Extracting the LEI Golden Copy (legal entities, and who owns whom) and the lists that name its codes |
| [Sourcing: GSA](sourcing/gsa/README.md) | Researched, not collected: the FACA advisory committee database |
| [Sourcing: ORCL](sourcing/orcl/README.md) | Extracting the UK Register of Consultant Lobbyists |
| [Sourcing: US House](sourcing/house/README.md) | Extracting the Clerk's financial disclosure, gift travel, lobbying and post-employment filings, the foreign travel reports, the Statement of Disbursements, the old spending reports and disclosure volumes that GPO has scanned, and the Members of Congress by Bioguide ID |
| [Sourcing: US Senate](sourcing/senate/README.md) | Extracting Senators' and candidates' financial disclosure reports, the gift rule travel filings, the post-employment reports, the Report of the Secretary of the Senate, the Senators and their committees, and the Lobbying Disclosure Act filings of LDA.gov |
| [Sourcing: politics](sourcing/POLITICS.md) | Candidate lobbying, political finance and ethics datasets, with access findings |
| [Knowledge base: BLS](knowledge-base/bls/README.md) | What the BLS tables mean and how to query them |
| [Knowledge base: Fannie Mae](knowledge-base/fanniemae/README.md) | What the loan performance rows mean and how to query them |
| [Knowledge base: FFIEC](knowledge-base/ffiec/README.md) | What the HMDA tables mean and how to query them |
| [Knowledge base: FRED](knowledge-base/fred/README.md) | What the FRED tables mean and how to query them |
| [Knowledge base: GLEIF](knowledge-base/gleif/README.md) | What LEI records, relationships, exceptions and their codes mean and how to query them |
| [Knowledge base: ORCL](knowledge-base/orcl/README.md) | What the tables of the UK lobbying register mean and how to query them |
| [Knowledge base: US House](knowledge-base/house/README.md) | What the House's financial disclosure, gift travel, lobbying and post-employment filings, its foreign travel reports, its spending records and the scanned volumes since 1824 mean, who sat in Congress since 1789, and how to query them |
| [Knowledge base: US Senate](knowledge-base/senate/README.md) | What Senators' financial disclosure reports and trades, the Senate's gift rule travel filings, its post-employment reports, its reports of its own spending, the lobbying filings since 1999, and its lists of Senators and committees mean and how to query them |
| [DuckLake specification](https://ducklake.select/docs/stable/specification/introduction) | The lakehouse format the lake is written in |
| [DuckLake docs](https://ducklake.select/docs/stable/) | Using DuckLake from DuckDB |
| [DuckDB](https://duckdb.org/) | In-process SQL engine behind every load and query |
| [DuckDB-Wasm](https://duckdb.org/docs/stable/clients/wasm/overview) | DuckDB in the browser, powering the console |
| [PostgreSQL](https://www.postgresql.org/) | The DuckLake catalog database writes go through |
| [Polars](https://pola.rs/) | DataFrame library for extraction and cleaning |
| [Narwhals](https://narwhals-dev.github.io/narwhals/) | DataFrame-agnostic API for the clean tables |
| [Cyclopts](https://cyclopts.readthedocs.io/en/stable/) | CLI framework for every command |
| [uv](https://docs.astral.sh/uv/) | Python package manager and workspace |
| [Pyrefly](https://pyrefly.org/) | Python type checker |
| [Ruff](https://docs.astral.sh/ruff/) | Python linter and formatter |
| [SQLFluff](https://www.sqlfluff.com/) | SQL linter |
| [just](https://just.systems/) | Command runner driving the repo |
| [JupyterLite](https://jupyterlite.readthedocs.io/en/stable/) | Jupyter running entirely in the browser |
| [Pyodide](https://pyodide.org/en/stable/) | CPython in WebAssembly, the notebook kernel |
| [OpenTofu](https://opentofu.org/) | Infrastructure as code for the sites |
| [Cloudflare Pages](https://developers.cloudflare.com/pages/) | Static hosting for all six hosts |
| [Wrangler](https://developers.cloudflare.com/workers/wrangler/) | Cloudflare CLI that deploys the sites |
| [Vite+](https://viteplus.dev/) | Unified web toolchain for the JS apps |
| [Astro](https://astro.build/) | Static site generator for these docs |
| [Pagefind](https://pagefind.app/) | Static full-text search for these docs |
| [Svelte](https://svelte.dev/) | UI framework for the console and the chart dashboards |
| [FRED](https://fred.stlouisfed.org/) | Federal Reserve Economic Data, St. Louis Fed |
| [BLS](https://www.bls.gov/) | U.S. Bureau of Labor Statistics |
| [Fannie Mae](https://capitalmarkets.fanniemae.com/credit-risk-transfer/single-family-credit-risk-transfer/fannie-mae-single-family-loan-performance-data) | Fannie Mae Single-Family Loan Performance Data |
| [FFIEC](https://www.ffiec.gov/) | Federal Financial Institutions Examination Council |
| [FFIEC HMDA platform](https://ffiec.cfpb.gov/) | HMDA data, published by the CFPB for the FFIEC |
| [ORCL](https://www.gov.uk/government/organisations/office-of-the-registrar-of-consultant-lobbyists) | Office of the Registrar of Consultant Lobbyists, UK |
| [GLEIF](https://www.gleif.org/en) | Global Legal Entity Identifier Foundation |
