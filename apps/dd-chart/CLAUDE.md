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

The scales are Fabio Crameri's Scientific colour maps. Take them from `palette` in `src/palette`, never as hex values:

| Scale            | Map                                                                                      | In `palette`                                         |
| ---------------- | ---------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| sequential       | lapaz by default; acton or buda where it doesn't suit, or for a second measure beside it | `sequential`; `sequentials.acton`, `.lapaz`, `.buda` |
| diverging        | cork: blue below, green above, near white at the centre                                  | `diverging`                                          |
| multi-sequential | bukavu: the colours jump at 0                                                            | `multi_sequential`                                   |
| cyclic           | vikO                                                                                     | `cyclic`                                             |

Continuous and binned scales take the same maps, through `continuous` and `discrete` (`cyclic` is one function, continuous only).

On every scale but the cyclic one, 1 is the map's clearest colour. Divide the data by the value it should clip at, so that value lands on 1, and clip it there: the scales only stop at the end of the tail, so a larger value left unclipped goes on getting darker.

| `continuous`     | 0                                            | 1                                            | Past 1                        |
| ---------------- | -------------------------------------------- | -------------------------------------------- | ----------------------------- |
| lapaz            | palest, close to the figure background       | clear blue                                   | indigo, near black at 1.5     |
| acton            | palest, close to the figure background       | rose                                         | plum, near black at 2.5       |
| buda             | yellow                                       | magenta                                      | no tail: it stops at 1        |
| diverging        | near white                                   | clear green; −1 clear blue                   | near black at ±2              |
| multi-sequential | the jump: mint just below, dark green from 0 | olive; −1 bright blue                        | pale at 2, near black at −2   |
| `cyclic`         | darkest plum                                 | 0 again; 0.25 blue, 0.5 pale, 0.75 red-brown | wraps round: there is no tail |

- **Clip at 1 by default**, on an ordinary large value rather than the maximum, and say in the key that the end colour takes everything beyond.
- **Go past 1** when the extremes need telling apart, or for ordered lines and dots, which are hard to see near 0. 1.5 is as far as most charts need; the last of a tail is hard to tell from black ink.
- **Start above 0** for thin marks: lapaz reaches 2:1 against the figure background at about 0.45 and 3:1 at about 0.85.
- **`discrete` counts in fifths**: step 5 is 1, so bins never reach a tail. Sequential steps are 0 to 5, the others −5 to 5.
- **`cyclic` takes a share of the turn**: `month / 12`, `hour / 24`, `degrees / 360`.

The site is light mode only. The page is `#feffb8`, set in `app.css`, and each figure on it has the palette's `figure_background`, over everything inside its border: a chart never paints that, or a dark field, behind itself. Only tooltips, messages and the field behind marks in the diverging scale are white, through `.on-white`.

Don't outline marks or swatches: no dark edge round a line, bar, dot, area or tile, and no wider dark line under a coloured one. Where marks of one colour touch, part them with a thin gap in `ink.surface`. A stroke is for a mark that is itself a line or hollow, and for what is hovered or selected.

Each figure has one dashed border, around its title, chart, key, notes and table view together. It is the `figure` class in `app.css`, which every dashboard's frame component puts on its `<section>`, so a chart never draws its own.

The default palette is `duckdata.ts`. Before changing it, copy it to `duckdata-v<version>.ts` and register both in `index.ts`.
