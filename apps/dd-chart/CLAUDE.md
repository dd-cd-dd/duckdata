To see and drive a page in headless Chromium, use `node scripts/browser.ts` (path from the repo root, runs from any cwd): screenshots, click/hover sequences, eval, console errors, raw Playwright via --js/--script and a kept-alive page via serve/--session, e.g. `node scripts/browser.ts 127.0.0.1:5180/#/lake --wait-idle --idle-ms 1500 --shot /tmp/lake.png`; read its `--help` first.

Choose a chart's colour scale by its data:

```
Ordered Data
├── Has a central value                    -> light colours for centre value
│   ├── All values diverge from / converge to it
│   │   ├── Small variations matter        -> Diverging, continuous
│   │   └── Small variations don't matter  -> Diverging, binned
│   └── Not all of them
│       ├── Small variations matter        -> Multi-sequential, continuous
│       └── Small variations don't matter  -> Multi-sequential, binned
└── No central value                       -> dark colours for high values
    ├── Periodic
    │   ├── Small variations matter        -> Cyclic, continuous
    │   └── Small variations don't matter  -> Cyclic, binned
    └── Not periodic
        ├── Small variations matter        -> Sequential, continuous
        └── Small variations don't matter  -> Sequential, binned

Categorical Data
├── Categories have natural colours
│   ├── Several share a colour             -> avoid that colour
│   └── Each colour is unique              -> use that colour
├── Repeated across charts                 -> same colours on all charts
└── More than five categories
    ├── All equally important
    │   └── All need to be shown
    │       ├── Yes                        -> cyclic
    │       └── No                         -> grey some out
    └── Not equally important              -> exclude some
```
