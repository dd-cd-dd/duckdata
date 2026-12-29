<script lang="ts">
  import chroma from "chroma-js";
  import { labelInk } from "../../../palette";
  import { deltaE, lightness, type Hex } from "../../palette/colour";
  import { palette } from "../../palette/palette.svelte";
  import { named, type Named } from "./pairs";

  // Each colour where charts put it: drawn on their background, then under the font and marker colour. Both
  // tables draw the same marks at the same sizes, then the fill again with nothing but its lightness.
  interface Row extends Named {
    /** What the marks are drawn on, and what they are drawn in. */
    readonly behind: Hex;
    readonly front: Hex;
    /** CIEDE2000 between the two. */
    readonly distance: number;
    /** The difference in L*, whichever is lighter. */
    readonly lightness: number;
    /** WCAG's contrast ratio, 1 to 21. */
    readonly contrast: number;
  }

  interface Comparison {
    readonly key: "page" | "marker";
    readonly title: string;
    readonly text: string;
    /** WCAG 2's least contrast for what matters most here, and what that is. */
    readonly least: { readonly ratio: number; readonly of: string };
    /** The colour with the least distance first. */
    readonly rows: readonly Row[];
  }

  const MARKS = [
    { name: "Fill", sizes: "" },
    { name: "Lines", sizes: "3, 2, 1 px" },
    { name: "Dots", sizes: "8, 5, 3 px" },
    { name: "Text", sizes: "15, 11 px" },
    { name: "Grey", sizes: "" },
  ] as const;
  const LINES = [
    { width: 3, path: "M2 10 L26 5 L50 11 L74 4 L98 8" },
    { width: 2, path: "M2 23 L26 17 L50 22 L74 18 L98 20" },
    { width: 1, path: "M2 34 L26 35 L50 29 L74 34 L98 30" },
  ] as const;
  const DOTS = [
    {
      size: 8,
      spots: [
        [12, 12],
        [38, 27],
        [66, 9],
        [88, 24],
      ],
    },
    {
      size: 5,
      spots: [
        [14, 30],
        [32, 9],
        [60, 31],
        [84, 10],
      ],
    },
    {
      size: 3,
      spots: [
        [25, 20],
        [50, 13],
        [52, 22],
        [74, 20],
        [73, 33],
        [96, 33],
      ],
    },
  ] as const;

  const rowsOf = (sides: (hex: Hex) => Pick<Row, "behind" | "front">): Row[] =>
    named(palette.colors)
      .map((colour) => {
        const { behind, front } = sides(colour.hex);
        return {
          ...colour,
          behind,
          front,
          distance: deltaE(behind, front),
          lightness: Math.abs(lightness(behind) - lightness(front)),
          contrast: chroma.contrast(behind, front),
        };
      })
      .toSorted((a, b) => a.distance - b.distance);

  const comparisons = $derived<readonly Comparison[]>([
    {
      key: "page",
      title: "On the background",
      text: "Each colour drawn on the figure background, then both as greys of the same lightness.",
      least: { ratio: 3, of: "lines and dots" },
      rows: rowsOf((hex) => ({ behind: palette.page, front: hex })),
    },
    {
      key: "marker",
      title: "Under the marker",
      text: "The font and marker colour drawn on each colour, then both as greys.",
      least: { ratio: 4.5, of: "small text" },
      rows: rowsOf((hex) => ({ behind: hex, front: palette.ink })),
    },
  ]);

  const and = new Intl.ListFormat("en-GB");
  /** Which colours miss the least contrast, in palette order. */
  function verdict({ rows, least }: Comparison): string {
    const low = rows
      .filter((r) => r.contrast < least.ratio)
      .map((r) => r.name)
      .toSorted();
    const limit = `${String(least.ratio)}:1, the least contrast WCAG asks of ${least.of}`;
    if (low.length === 0) return `All seven reach ${limit}.`;
    if (low.length === rows.length) return `None reaches ${limit}.`;
    return `${low.length === 1 ? "Colour" : "Colours"} ${and.format(low)} ${low.length === 1 ? "misses" : "miss"} ${limit}.`;
  }

  /** A colour with its hue and chroma taken away. */
  const grey = (hex: Hex): string => chroma.lab(lightness(hex), 0, 0).hex();
</script>

<!-- A block with a hole in it and the disc that left the hole: each colour inside the other. -->
{#snippet block(behind: string, front: string)}
  <svg class="block h-10 w-full" style:background={behind} aria-hidden="true">
    <rect x="8%" y="5" width="46%" height="30" fill={front} />
    <circle cx="31%" cy="20" r="6" fill={behind} />
    <circle cx="77%" cy="20" r="6" fill={front} />
  </svg>
{/snippet}

<div class="font-chart grid gap-x-8 gap-y-8 lg:grid-cols-2">
  {#each comparisons as comparison (comparison.key)}
    {@const { key, title, text, rows } = comparison}
    <figure class="min-w-0 space-y-2" data-against={key}>
      <figcaption class="text-sm lg:min-h-20">
        <strong class="block">{title}</strong>
        {text} Lowest ΔE first. {verdict(comparison)}
      </figcaption>
      <table
        class="w-full table-fixed border-separate border-spacing-x-0 border-spacing-y-0.5 text-sm tabular-nums"
      >
        <thead>
          <tr class="align-bottom text-xs">
            <th class="w-6"><span class="sr-only">Colour</span></th>
            {#each MARKS as { name, sizes } (name)}
              <th class="px-0.5 pb-1.5 text-left font-normal" scope="col">
                {name}
                {#if sizes !== ""}<span class="hidden whitespace-nowrap sm:block">{sizes}</span
                  >{/if}
              </th>
            {/each}
            <th class="w-13 pr-0.5 pb-1.5 text-right font-normal" scope="col">ΔE</th>
            <th class="w-13 pr-0.5 pb-1.5 text-right font-normal" scope="col">ΔL</th>
          </tr>
        </thead>
        <tbody>
          {#each rows as row (row.name)}
            <tr data-colour={row.name}>
              <th class="p-0 font-normal" scope="row">
                <span
                  class="block h-10 leading-10"
                  style:background={row.hex}
                  style:color={labelInk(row.hex)}>{row.name}</span
                >
              </th>
              <td class="p-0">{@render block(row.behind, row.front)}</td>
              <td class="p-0" style:background={row.behind}>
                <svg
                  class="block h-10 w-full"
                  viewBox="0 0 100 40"
                  preserveAspectRatio="none"
                  aria-hidden="true"
                >
                  {#each LINES as { width, path } (width)}
                    <path
                      d={path}
                      fill="none"
                      stroke={row.front}
                      stroke-width={width}
                      vector-effect="non-scaling-stroke"
                    />
                  {/each}
                </svg>
              </td>
              <td class="p-0" style:background={row.behind}>
                <svg class="block h-10 w-full" aria-hidden="true">
                  {#each DOTS as { size, spots } (size)}
                    {#each spots as [x, y] (x)}
                      <circle cx="{x}%" cy={y} r={size / 2} fill={row.front} />
                    {/each}
                  {/each}
                </svg>
              </td>
              <td class="p-0 pl-1 leading-none whitespace-nowrap" style:background={row.behind}>
                <span class="block text-[15px]" style:color={row.front}>Ab 1</span>
                <span class="mt-1 block text-[11px]" style:color={row.front}>Ab 1</span>
              </td>
              <td class="p-0">{@render block(grey(row.behind), grey(row.front))}</td>
              {#each ["distance", "lightness"] as const as figure (figure)}
                {@const least = row[figure] === Math.min(...rows.map((r) => r[figure]))}
                <td class="p-0 pl-1 text-right">
                  <span
                    class={["block px-0.5", least && "bg-ink font-semibold"]}
                    style:color={least ? labelInk(palette.ink) : undefined}
                    >{row[figure].toFixed(1)}</span
                  >
                </td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
    </figure>
  {/each}
</div>
