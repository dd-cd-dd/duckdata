<script lang="ts">
  // A ladder of bars in three groups, each on its own axis because each asks another question of
  // the same client rows, and beside it one name up close: the client rows under each spelling
  // that the foldings read as one.
  import { ink, palette } from "../../../palette";
  import { formatCount, formatQuarters, plural } from "../format";
  import { OTHERS } from "../neutral";
  import RadioGroup from "../RadioGroup.svelte";
  import Bars from "./Bars.svelte";
  import { RIGHT, hatchCss, type Bar, type Texture } from "./bar";
  import {
    EXAMPLES,
    EXAMPLE_OPTIONS,
    inWords,
    type Counting,
    type ExampleKey,
    type Kind,
    type Rung,
    type Spelling,
  } from "./load";

  let { counting }: { counting: Counting } = $props();
  // The picker stands on the panel it redraws, which on a phone is a screen below the title.
  let example = $state<ExampleKey>("pfizer");

  /**
   * The one hue is the count of names, the same number wherever it stands; every other bar is the
   * grey. A folding of ours is the grey hatched, not a tint of it: a tint is the lighter bar on a
   * light figure and the darker one on a dark figure.
   */
  const NAMES = palette.categorical[0];
  const COLOUR: Readonly<Record<Kind, string>> = { names: NAMES, other: OTHERS, ours: OTHERS };
  const TEXTURE: Readonly<Record<Kind, Texture>> = {
    names: "solid",
    other: "solid",
    ours: "hatched",
  };
  /** The key is drawn here, as the shared one has no hatched swatch. */
  const key: readonly { readonly label: string; readonly background: string }[] = $derived([
    { label: `Names: the same ${formatCount(counting.names)} in each group`, background: NAMES },
    { label: "Another count", background: OTHERS },
    { label: "Our folding, not a lake key", background: hatchCss(OTHERS) },
  ]);

  type RungBar = Bar & { readonly rung: Rung };
  type NameBar = Bar & { readonly spelling: Spelling };

  let width = $state(0);
  let ladderWidth = $state(0);
  const split = $derived(width >= 880);
  const gutter = $derived(ladderWidth >= 520 ? 176 : 0);
  const groups = $derived(
    counting.ladders.map((ladder) => ({
      ladder,
      bars: ladder.rungs.map((rung, i): RungBar => ({
        id: rung.id,
        label: rung.label,
        mark: rung.mark,
        value: rung.value,
        colour: COLOUR[rung.kind],
        texture: TEXTURE[rung.kind],
        // Only the steps that are written out are drawn: those of the spelling.
        above: rung.note.length > 0 ? (ladder.rungs[i - 1]?.value ?? rung.value) : rung.value,
        note: rung.note,
        rung,
      })),
    })),
  );
  const fold = $derived(counting.examples[example]);
  const spellings = $derived(
    fold.names.map((spelling): NameBar => ({
      id: spelling.name,
      label: `“${spelling.name}”`,
      mark: spelling.record ? "" : "no client record",
      value: spelling.rows,
      // Client rows, not names: the grey. A name without a record is an outline, in the ink of a
      // mark that is a line alone.
      colour: spelling.record ? OTHERS : ink.mixed,
      texture: spelling.record ? "solid" : "hollow",
      above: spelling.rows,
      note: [],
      spelling,
    })),
  );
  const most = $derived(Math.max(...fold.names.map((n) => n.rows)));
  const recorded = $derived(fold.names.filter((n) => n.record).length);
  const capital = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1);
</script>

<ul class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label="What a bar counts">
  {#each key as item (item.label)}
    <li class="inline-flex items-center gap-1.5">
      <span
        class="inline-block size-2.5 shrink-0 rounded-[2px]"
        style:background={item.background}
        style:outline={item.background === NAMES ? undefined : `1px solid ${OTHERS}`}
        style:outline-offset="-1px"
      ></span>
      {item.label}
    </li>
  {/each}
</ul>

<div
  class="grid gap-x-10 gap-y-6"
  style:grid-template-columns={split ? "minmax(0, 3fr) minmax(0, 2fr)" : "minmax(0, 1fr)"}
  bind:clientWidth={width}
>
  <div class="space-y-3" bind:clientWidth={ladderWidth}>
    {#each groups as { ladder, bars } (ladder.id)}
      <div>
        <h3 class="axis-title mb-1.5">
          {ladder.title}<span class="font-normal text-secondary">: {ladder.axis}</span>
        </h3>
        <Bars
          {bars}
          max={ladder.max}
          {gutter}
          label="{ladder.title}: {bars
            .map((b) => `${b.label} ${formatCount(b.value)}`)
            .join(', ')}."
        >
          {#snippet tip({ rung }: RungBar)}
            <div class="w-72 whitespace-normal">
              <p class="flex justify-between gap-3 text-[13px] font-semibold">
                <span
                  >{rung.label}{#if rung.mark !== ""}<span class="font-normal text-secondary"
                      >, {rung.mark}</span
                    >{/if}</span
                >
                <span class="tabular-nums">{formatCount(rung.value)}</span>
              </p>
              <p class="mt-0.5 text-secondary">{rung.says}</p>
              {#if rung.fewer > 0}
                <p class="mt-1.5">
                  <span class="font-semibold tabular-nums">{formatCount(rung.fewer)} fewer</span>
                  than {rung.than}
                </p>
              {/if}
              {#if rung.merges.length > 0}
                <p class="mt-1.5 border-t border-hairline pt-1 text-secondary">
                  The largest merges of this step, by client rows
                </p>
                <table class="w-full tabular-nums">
                  <tbody>
                    {#each rung.merges as merge (merge.names.join())}
                      <tr class="align-top">
                        <td class="pr-3">{merge.names.join(" = ")}</td>
                        <td class="text-right">{formatCount(merge.rows)}</td>
                      </tr>
                    {/each}
                  </tbody>
                </table>
              {/if}
            </div>
          {/snippet}
        </Bars>
      </div>
    {/each}
    <!-- The rung no folding reaches: a bar with no end and no value, as wide as the plots above. -->
    <div class={["mark-label flex flex-wrap items-center gap-y-1"]}>
      <span
        class={["shrink-0", gutter > 0 && "pr-2.5 text-right"]}
        style:width={gutter === 0 ? "100%" : `${String(gutter)}px`}>Organisations</span
      >
      <span class="flex-1 border border-dashed border-mixed px-2 py-px text-secondary">
        not countable: the register gives clients no identifier
      </span>
      <span class="shrink-0 pl-1.5 font-semibold" style:width="{RIGHT}px">?</span>
    </div>
  </div>

  <div class="space-y-2">
    <RadioGroup label="Example" options={EXAMPLE_OPTIONS} bind:value={example} />
    <h3 class="axis-title">
      One name up close, {EXAMPLES[example]}<span class="font-normal text-secondary"
        >: client rows under each name, {formatQuarters(
          Math.min(...fold.names.map((n) => n.first)),
          Math.max(...fold.names.map((n) => n.last)),
        )}</span
      >
    </h3>
    <Bars
      bars={spellings}
      max={Math.max(5, Math.ceil(most / 5) * 5)}
      gutter={0}
      label="Client rows under each name that folds to {EXAMPLES[example]}: {spellings
        .map((b) => `${b.spelling.name} ${formatCount(b.value)}`)
        .join(', ')}."
    >
      {#snippet tip({ spelling }: NameBar)}
        <div class="w-64 whitespace-normal">
          <p class="text-[13px] font-semibold">“{spelling.name}”</p>
          <table class="mt-0.5 w-full tabular-nums">
            <tbody>
              <tr>
                <td class="pr-3">Client rows</td>
                <td class="text-right">{formatCount(spelling.rows)}</td>
              </tr>
              <tr>
                <td class="pr-3">Firms that listed it</td>
                <td class="text-right">{formatCount(spelling.firms)}</td>
              </tr>
              <tr>
                <td class="pr-3">Quarters</td>
                <td class="text-right"
                  >{formatCount(spelling.quarters)}
                  <span class="text-secondary"
                    >({formatQuarters(spelling.first, spelling.last)})</span
                  ></td
                >
              </tr>
              <tr>
                <td class="pr-3">Client record</td>
                <td class="text-right">{spelling.record ? "yes" : "none"}</td>
              </tr>
            </tbody>
          </table>
          <p class="mt-1.5 border-t border-hairline pt-1 text-secondary">
            Folds to ‘{spelling.punct}’ without punctuation and to ‘{fold.key}’ without legal form.
          </p>
        </div>
      {/snippet}
    </Bars>
    <p class="text-sm font-semibold">
      {capital(inWords(fold.names.length))} names, {formatCount(fold.rows)} rows, {plural(
        fold.firms,
        "firm",
      )}: one company?
    </p>
    <p class="max-w-prose text-xs text-secondary">
      The register’s list of clients has a record for {inWords(recorded)} of the {inWords(
        fold.names.length,
      )}; an outlined bar has none. The two foldings read {formatCount(counting.shared)} names as {formatCount(
        counting.folds.length,
      )} in this way, at most {inWords(counting.largest)} as one.
    </p>
  </div>
</div>
