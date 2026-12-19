<script lang="ts">
  import { onMount, tick } from "svelte";
  import type { Space } from "../builder/space";
  import { deltaE, type Hex } from "../colour";
  import { editor } from "../palette.svelte";
  import Controls from "./Controls.svelte";
  import type { Alternative } from "./explore";
  import { startingParameters, type Parameters, type Problem, type WayOut } from "./model";
  import Result from "./Result.svelte";
  import { openSolver, type Filled, type Progress, type Solver } from "./solver";

  // The solver's window, there only while it is open. It empties one slot of the palette, holds the
  // other six and solves again at every change; the palette itself changes only with the last button.
  let {
    space,
    slot,
    onclose,
  }: {
    /** The builder's colour space, which the search starts from. */
    space: Space;
    /** The id of the swatch to take out first. */
    slot: number;
    onclose: () => void;
  } = $props();

  const swatches = $derived(editor.swatches);
  /** The slot picked in here, once one is. */
  let picked = $state<number>();
  const missing = $derived(swatches.find((s) => s.id === (picked ?? slot)) ?? swatches[0]);
  /** The slot to go on to: the last that is not locked, as the builder opens with. */
  const next = $derived(editor.free.findLast((s) => s !== missing));
  /** What differs from the starting parameters, which depend on the colour taken out. */
  let changes = $state.raw<Partial<Parameters>>({});

  const others = $derived(swatches.filter((s) => s !== missing).map((s) => s.hex));
  const starting = $derived(startingParameters(space, missing.hex, others));
  const problem = $derived<Problem>({
    others,
    page: editor.page,
    ink: editor.ink,
    parameters: { ...starting, ...changes },
  });

  let solver = $state.raw<Solver>();
  let progress = $state.raw<Progress>({ phase: "loading" });
  let last = $state.raw<{ readonly problem: Problem; readonly filled: Filled }>();

  /** The last answer is to the parameters as they are now. */
  const current = $derived(last?.problem === problem);
  const best = $derived(last?.filled.kind === "found" ? last.filled.colour : undefined);
  /** The alternatives last found for this slot, kept in sight while the next are looked for. */
  let offered = $state.raw<readonly Alternative[]>([]);
  /** The candidate picked and the one under the pointer, while there are any but the best. */
  let chosen = $state<Hex>();
  let pointed = $state<Hex>();
  const candidate = (hex: Hex | undefined) => offered.find((x) => x.hex === hex)?.hex ?? best?.hex;
  /** The colour the buttons use, and the one the window shows in the slot. */
  const found = $derived(best && candidate(chosen));
  const shown = $derived(best && candidate(pointed ?? chosen));
  const looking = $derived(last?.filled.kind === "found" && last.filled.alternatives === "looking");
  /** While others are looked for, the one picked is of the answer before and may no longer fit. */
  const usable = $derived(
    current && found !== undefined && found !== missing.hex && (found === best?.hex || !looking),
  );
  const waiting = $derived(
    current
      ? undefined
      : progress.phase === "loading"
        ? "Loading the solver…"
        : progress.phase === "solving"
          ? `Solving, ${String(progress.pass)} of ${String(progress.passes)}…`
          : "Solving…",
  );

  let dialog = $state<HTMLDialogElement>();
  const focusSlot = () => dialog?.querySelector<HTMLInputElement>("input:checked")?.focus();
  onMount(() => {
    const opened = openSolver((now) => (progress = now));
    solver = opened;
    dialog?.showModal();
    focusSlot();
    return opened.close;
  });

  $effect(() => {
    const asked = problem;
    const answered = (filled: Filled) => {
      last = { problem: asked, filled };
    };
    void solver?.fill(asked, answered).then((filled) => {
      // Cancelled means that a later one was asked for, and will answer.
      if (filled.kind === "cancelled") return;
      answered(filled);
      const { alternatives } = filled.kind === "found" ? filled : { alternatives: [] };
      offered = typeof alternatives === "string" ? [] : alternatives;
      // A candidate picked stays so for as long as it is found.
      if (!offered.some(({ hex }) => hex === chosen)) chosen = undefined;
    });
  });

  function pick(id: number): void {
    picked = id;
    last = undefined;
    offered = [];
    chosen = pointed = undefined;
    // The hue goes back to that of the colour now taken out; the other settings stay.
    const { hue, ...rest } = changes;
    if (hue !== undefined) changes = rest;
  }

  /** Makes only the changes named: the other settings may have moved on since the answer. */
  function loosen({ changes: needed, parameters }: WayOut): void {
    for (const { restriction } of needed)
      changes =
        restriction === "h" || restriction === "c" || restriction === "l"
          ? {
              ...changes,
              space: { ...problem.parameters.space, [restriction]: parameters.space[restriction] },
            }
          : { ...changes, [restriction]: parameters[restriction] };
  }

  /** Puts the colour in its slot, then closes the window or takes out the next colour. */
  async function apply(goOn: number | undefined): Promise<void> {
    if (found === undefined || !usable) return;
    editor.change(missing.id, { hex: found });
    if (goOn === undefined) {
      dialog?.close();
      return;
    }
    pick(goOn);
    await tick();
    // The button pressed is disabled while the solver works, and so loses the focus.
    focusSlot();
    dialog?.scrollTo(0, 0);
  }
</script>

{#snippet padlock()}
  <svg class="inline h-2.5 w-2 align-baseline" viewBox="0 0 8 10" aria-hidden="true">
    <rect y="4" width="8" height="6" fill="currentColor" />
    <path d="M2 4V2.5a2 2 0 0 1 4 0V4" fill="none" stroke="currentColor" />
  </svg>
{/snippet}

<dialog
  bind:this={dialog}
  class="m-auto max-h-dvh w-full max-w-4xl scroll-pt-32 scroll-pb-18 overscroll-contain border border-(--ink) bg-(--page) text-sm text-(--ink) max-sm:h-dvh max-sm:max-w-none max-sm:border-0 sm:max-h-[calc(100dvh-2rem)] sm:w-[calc(100%-2rem)]"
  aria-labelledby="solver-title"
  closedby="any"
  {onclose}
>
  <header class="flex items-start justify-between gap-4 px-4 pt-4">
    <div>
      <h2 id="solver-title" class="text-lg font-semibold">Fill a missing colour</h2>
      <p>
        Pick the colour to take out. The solver finds colours to replace it and keeps the other six.
      </p>
    </div>
    <button
      type="button"
      class="cursor-pointer px-2 text-xl leading-7"
      aria-label="Close"
      onclick={() => dialog?.close()}>×</button
    >
  </header>

  <fieldset class="sticky top-0 z-10 border-b border-(--rule) bg-(--page) px-4 pt-3 pb-2">
    <legend class="sr-only">Colour to take out</legend>
    <div class="grid grid-cols-7 gap-1.5 sm:gap-3">
      {#each swatches as swatch, i (swatch.id)}
        {@const out = swatch === missing}
        <label
          class={[
            "relative text-center text-xs tabular-nums has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-(--ink)",
            !swatch.locked && "cursor-pointer",
          ]}
        >
          <input
            type="radio"
            class="absolute inset-0 cursor-[inherit] opacity-0"
            name="solver-missing"
            value={swatch.id}
            checked={out}
            disabled={swatch.locked}
            aria-label="Colour {i + 1}, {swatch.hex}{swatch.locked ? ', locked' : ''}"
            onchange={() => {
              pick(swatch.id);
            }}
          />
          <span
            class={["block h-12", out && "border-2 border-dashed border-(--ink)"]}
            style:background={out ? shown : swatch.hex}
          ></span>
          <span class="mt-1 block">
            {#if out}<strong>{i + 1} out</strong>{:else}{i + 1}{/if}
            {#if swatch.locked}{@render padlock()}{/if}
          </span>
          <span class="block">
            {#if !out && shown !== undefined}{deltaE(shown, swatch.hex).toFixed(
                0,
              )}{:else}&nbsp;{/if}
          </span>
        </label>
      {/each}
    </div>
    <p class="mt-2 text-xs">
      {#if shown !== undefined}Under the others: their ΔE to the colour in the gap.{/if}
      {#if editor.free.length < 7}{@render padlock()} Locked in the builder.{/if}
      &nbsp;
    </p>
  </fieldset>

  <div class="grid gap-x-8 gap-y-6 px-4 py-4 md:grid-cols-2">
    <Result
      removed={missing.hex}
      {problem}
      {starting}
      filled={last?.filled}
      {waiting}
      {offered}
      {found}
      {shown}
      onchoose={(hex: Hex) => (chosen = hex)}
      onpoint={(hex: Hex | undefined) => (pointed = hex)}
      onloosen={loosen}
      onretry={() => {
        // The same settings as a new object are a new problem to the solver.
        last = undefined;
        changes = { ...changes };
      }}
    />
    <Controls
      parameters={problem.parameters}
      own={changes.hue === undefined}
      onchange={(change: Partial<Parameters>) => (changes = { ...changes, ...change })}
    />
  </div>

  <footer
    class="sticky bottom-0 flex flex-wrap items-center gap-x-2 gap-y-2 border-t border-(--rule) bg-(--page) px-4 py-3 sm:gap-x-4"
  >
    <button
      type="button"
      class="cursor-pointer bg-(--ink) px-3 py-1.5 font-semibold text-(--page) disabled:cursor-default disabled:opacity-40"
      disabled={!usable}
      onclick={() => apply(undefined)}>Use this colour</button
    >
    {#if next !== undefined}
      <button
        type="button"
        class="cursor-pointer border border-(--ink) px-3 py-1.5 font-semibold disabled:cursor-default disabled:opacity-40"
        disabled={!usable}
        onclick={() => apply(next.id)}>Use it, then fill {swatches.indexOf(next) + 1}</button
      >
    {/if}
    <button
      type="button"
      class="cursor-pointer underline underline-offset-2"
      onclick={() => dialog?.close()}>Close</button
    >
    {#if Object.keys(changes).length > 0}
      <button
        type="button"
        class="ml-auto cursor-pointer underline underline-offset-2"
        onclick={() => (changes = {})}>Reset settings</button
      >
    {/if}
  </footer>
</dialog>

<style>
  dialog::backdrop {
    background: color-mix(in oklab, var(--page) 70%, transparent);
  }
</style>
