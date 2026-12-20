Charts are drawn with LayerChart: see its [docs](https://www.layerchart.com/docs/getting-started), or their [index for LLMs](https://www.layerchart.com/llms.txt).

Choosing a colour - take all that apply

```
Ordered data where …
├── values are periodic (angle, time of day, month)      -> cyclic scale
├── values are not periodic
│   ├── there is a central value
│   │   ├── values deviate from a neutral reference      -> diverging, light at centre
│   │   │   └── most values fall on one side of it       -> asymmetric diverging
│   │   └── two regimes meet at a critical threshold     -> multi-sequential,
│   │                                                       abrupt change at threshold
│   └── there is no central value                        -> sequential, dark = high
├── small differences matter                             -> continuous
└── small differences don't matter                       -> binned (≈3–7 steps)

Categorical data where …
├── the categories have a natural order                  -> wrong tree. Go back to
│                                                           Ordered data, binned
└── the categories have no natural order
    ├── they appeared on earlier charts                  -> use previous mappings
    ├── this is the only or first chart                  -> use the first N colours
    ├── some have natural colours                        -> use those instead
    │   └── several share the same natural colour        -> give it to the most important
    └── there are more than 5
        ├── some matter more than others                 -> highlight those, grey the rest
        ├── all matter equally                           -> small multiples / direct labels / position
        └── there is a long tail of minor ones           -> group into "Other"
```
