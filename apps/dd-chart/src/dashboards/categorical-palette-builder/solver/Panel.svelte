<script lang="ts">
  import { onMount, tick } from "svelte";
  import type { Space } from "../../palette/space";
  import { averageDistance, deltaE, type Hex } from "../../palette/colour";
  import { editor, palette, type Swatch } from "../../palette/palette.svelte";
  import Controls from "./Controls.svelte";
  import type { Alternative } from "./explore";
  import {
    compared,
    startingParameters,
    type Candidate,
    type Missing,
    type Parameters,
    type Problem,
    type Slot,
    type WayOut,
  } from "./model";
  import Result from "./Result.svelte";
  import { openSolver, type Filled, type Progress, type Solver } from "./solver";
  import { weakest } from "./weakest";
  import Ways from "./Ways.svelte";

  // The solver's window, there only while it is open. It empties one slot of the palette or takes the
  // figure background away, holds the rest and solves again at every change; the palette itself changes
  // only with the last button.
  let {
    space,
    slot,
    onclose,
  }: {
    /** The builder's colour space, which the search starts from. */
    space: Space;
    /** What to take out first. */
    slot: Slot;
    onclose: () => void;
  } = $props();

  const swatches = $derived(editor.swatches);
  /** What was picked in here, once something is. */
  let picked = $state<Slot>();
  /** The swatch taken out, or "background". */
  const out = $derived.by((): Swatch | "background" => {
    const at = picked ?? slot;
    return at === "background" ? at : (swatches.find((s) => s.id === at) ?? swatches[0]);
  });
  const missing = $derived<Missing>(out === "background" ? "background" : "colour");
  const outId = $derived<Slot>(out === "background" ? out : out.id);
  const removed = $derived(out === "background" ? editor.page : out.hex);
  /** The colour to replace first: one that is not locked, while there is any. */
  const suggested = $derived(
    weakest(editor.free.length > 0 ? editor.free : swatches, swatches, editor.page, editor.ink),
  );
  /**
   * What differs from the starting parameters, which depend on the colour taken out. Those of a colour
   * and of the background are apart, as each starts from restrictions of its own.
   */
  let changed = $state.raw<Readonly<Record<Missing, Partial<Parameters>>>>({
    colour: {},
    background: {},
  });
  const changes = $derived(changed[missing]);
  const change = (to: Partial<Parameters>) => (changed = { ...changed, [missing]: to });

  const others = $derived(swatches.filter((s) => s !== out).map((s) => s.hex));
  const starting = $derived(startingParameters(space, missing, removed, others, editor.ink));
  const problem = $derived<Problem>({
    missing,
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
  /** What each restriction costs, kept in sight likewise. */
  let costly = $state.raw<readonly WayOut[]>([]);
  const costed = $derived(last?.filled.kind === "found" ? last.filled.costs : undefined);
  /** The candidate picked and the one under the pointer, while there are any but the best. */
  let chosen = $state<Hex>();
  let pointed = $state<Hex>();
  const candidate = (hex: Hex | undefined) => offered.find((x) => x.hex === hex)?.hex ?? best?.hex;
  /** The colour the buttons use, and the one the window shows in the slot. */
  const found = $derived(best && candidate(chosen));
  const shown = $derived(best && candidate(pointed ?? chosen));
  /** The seven and the background with another colour in place of what is taken out. */
  const withColour = (hex: Hex) => ({
    seven: swatches.map((s) => (s === out ? { ...s, hex } : s)),
    page: out === "background" ? hex : editor.page,
  });
  /** The slot to go on to: the weakest once the colour found is in its place. */
  const next = $derived.by(() => {
    const { seven, page } = withColour(found ?? removed);
    const rest = seven.filter((s) => s.id !== outId);
    const free = rest.filter((s) => !s.locked);
    return weakest(free.length > 0 ? free : rest, seven, page, editor.ink)?.swatch.id;
  });
  /** What the change does to all seven: the least distance, as of the weakest, and the average. */
  const [was, is] = $derived(
    ([removed, shown ?? removed] as const).map((hex) => {
      const { seven, page } = withColour(hex);
      return {
        least: weakest(seven, seven, page, editor.ink)?.distance.toFixed(1),
        average: averageDistance(seven.map((s) => s.hex)).toFixed(1),
      };
    }),
  );
  const looking = $derived(last?.filled.kind === "found" && last.filled.alternatives === "looking");
  /** While others are looked for, the one picked is of the answer before and may no longer fit. */
  const usable = $derived(
    current && found !== undefined && found !== removed && (found === best?.hex || !looking),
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
      // Cancelled means that a later one was asked for, and will answer.
      if (filled.kind === "cancelled") return;
      last = { problem: asked, filled };
      const { alternatives, costs } =
        filled.kind === "found" ? filled : { alternatives: [], costs: [] };
      if (costs !== "looking") costly = costs === "failed" ? [] : costs;
      if (alternatives === "looking") return;
      offered = alternatives === "failed" ? [] : alternatives;
      // A candidate picked stays so for as long as it is found.
      if (!offered.some(({ hex }) => hex === chosen)) chosen = undefined;
    };
    void solver?.fill(asked, answered).then(answered);
  });

  function pick(id: Slot): void {
    picked = id;
    last = undefined;
    offered = [];
    costly = [];
    chosen = pointed = undefined;
    // The hue goes back to that of the colour now taken out; the other settings stay.
    const { hue, ...rest } = changes;
    if (hue !== undefined) change(rest);
  }

  /** Makes only the changes named: the other settings may have moved on since the answer. */
  function loosen({ changes: needed, parameters }: WayOut): void {
    for (const { restriction } of needed)
      change(
        restriction === "h" || restriction === "c" || restriction === "l"
          ? {
              ...changes,
              space: { ...problem.parameters.space, [restriction]: parameters.space[restriction] },
            }
          : { ...changes, [restriction]: parameters[restriction] },
      );
  }

  /** Puts the colour in its slot, then closes the window or takes out the next colour. */
  async function apply(goOn: Slot | undefined): Promise<void> {
    if (found === undefined || !usable) return;
    if (out === "background") editor.page = found;
    else editor.change(out.id, { hex: found });
    if (goOn === undefined) {
      dialog?.close();
      return;
    }
    await go(goOn);
  }

  async function go(to: Slot): Promise<void> {
    pick(to);
    await tick();
    // The button pressed is disabled while the solver works, or gone, and so loses the focus.
    focusSlot();
    dialog?.scrollTo(0, 0);
  }

  /** The changes of colour before the window opened are the builder's to undo. */
  const before = editor.steps;
  let restrictions = $state<HTMLElement>();
</script>

{#snippet padlock()}
  <svg class="inline h-2.5 w-2 align-baseline" viewBox="0 0 8 10" aria-hidden="true">
    <rect y="4" width="8" height="6" fill="currentColor" />
    <path d="M2 4V2.5a2 2 0 0 1 4 0V4" fill="none" stroke="currentColor" />
  </svg>
{/snippet}

<dialog
  bind:this={dialog}
  class="m-auto max-h-dvh w-full max-w-4xl scroll-pt-60 scroll-pb-18 overscroll-contain border border-ink bg-surface text-sm text-ink max-sm:h-dvh max-sm:max-w-none max-sm:border-0 sm:max-h-[calc(100dvh-2rem)] sm:w-[calc(100%-2rem)]"
  aria-labelledby="solver-title"
  closedby="any"
  {onclose}
>
  <header class="flex items-start justify-between gap-4 px-4 pt-4">
    <div>
      <h2 id="solver-title" class="text-lg font-semibold">
        {out === "background" ? "Optimise the background" : "Fill a missing colour"}
      </h2>
      <p>
        Pick a colour or the background to take out. The rest stay.
        {#if suggested}
          Weakest{editor.free.length > 0 && editor.free.length < 7 ? " not locked" : ""}:
          <strong>{swatches.indexOf(suggested.swatch) + 1}</strong>, {suggested.distance.toFixed(1)} ΔE
          from {typeof suggested.nearest === "string"
            ? suggested.nearest
            : swatches.indexOf(suggested.nearest) + 1}.
        {/if}
      </p>
    </div>
    <button
      type="button"
      class="cursor-pointer px-2 text-xl leading-7"
      aria-label="Close"
      onclick={() => dialog?.close()}>×</button
    >
  </header>

  <fieldset class="sticky top-0 z-10 border-b border-hairline bg-surface px-4 pt-3 pb-2">
    <legend class="sr-only">Colour to take out</legend>
    <div
      class="p-2 sm:p-3"
      style:background={out === "background" ? (shown ?? removed) : palette.page}
      style:color={editor.ink}
    >
      <div class="grid grid-cols-7 gap-1.5 sm:gap-3">
        {#each swatches as swatch, i (swatch.id)}
          {@const gone = swatch === out}
          <label
            class="relative cursor-pointer text-center text-xs tabular-nums has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ink"
          >
            <input
              type="radio"
              class="absolute inset-0 cursor-[inherit] opacity-0"
              name="solver-missing"
              value={swatch.id}
              checked={gone}
              aria-label="Colour {i + 1}, {swatch.hex}{swatch.locked ? ', locked' : ''}"
              onchange={() => {
                pick(swatch.id);
              }}
            />
            <span
              class={["block h-12", gone && "border-2 border-dashed border-current"]}
              style:background={gone ? shown : swatch.hex}
            ></span>
            <span class="mt-1 block">
              {#if gone}<strong>{i + 1} out</strong>{:else}{i + 1}{/if}
              {#if swatch.locked}{@render padlock()}{/if}
            </span>
            <span class="block">
              {#if !gone && shown !== undefined}{deltaE(shown, swatch.hex).toFixed(
                  0,
                )}{:else}&nbsp;{/if}
            </span>
          </label>
        {/each}
      </div>
      <label
        class={[
          "relative mt-2 block cursor-pointer border border-dashed py-0.5 text-center text-xs has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-current",
          out === "background"
            ? "border-current"
            : "border-transparent underline underline-offset-2",
        ]}
      >
        <input
          type="radio"
          class="absolute inset-0 cursor-[inherit] opacity-0"
          name="solver-missing"
          value="background"
          checked={out === "background"}
          aria-label="Background, {editor.page}"
          onchange={() => {
            pick("background");
          }}
        />
        {#if out === "background"}<strong>Background out</strong>{:else}Background{/if}
      </label>
    </div>
    <p class="mt-2 text-xs tabular-nums">
      {#if shown !== undefined && was && is}
        Closest two, with the background and font: {was.least} → <strong>{is.least}</strong> ΔE.
        {#if out !== "background"}
          Average of the seven: {was.average} → <strong>{is.average}</strong>.
        {/if}
        Under the colours: ΔE to {out === "background" ? "the background" : "the gap"}.
      {/if}
      &nbsp;
    </p>
  </fieldset>

  <div class="grid gap-x-8 gap-y-6 px-4 py-4 md:grid-cols-2">
    <Result
      {removed}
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
        change({ ...changes });
      }}
    />
    <div class="space-y-4">
      <Controls
        {missing}
        {others}
        parameters={problem.parameters}
        own={changes.hue === undefined}
        onchange={(next: Partial<Parameters>) => change({ ...changes, ...next })}
      />
      {#if best !== undefined}
        {@const done = current && costed !== "looking"}
        <section
          bind:this={restrictions}
          class="space-y-2 border-t border-hairline pt-3 outline-none"
          aria-labelledby="solver-costs"
          tabindex="-1"
        >
          <h3 id="solver-costs">What each restriction costs</h3>
          <p class="text-xs">
            {#if costly.length > 0}
              The best colour without it, against the best now.
            {:else if !done}
              Working it out…
            {:else if costed === "failed"}
              The solver failed.
            {:else}
              Nothing: no restriction keeps out a better colour.
            {/if}
          </p>
          <Ways
            ways={costly}
            note={({ colour }: { readonly colour: Candidate }) =>
              compared(problem.parameters, colour, best)}
            disabled={!done}
            onloosen={(way: WayOut) => {
              loosen(way);
              restrictions?.focus();
            }}
          />
        </section>
      {/if}
    </div>
  </div>

  <footer
    class="sticky bottom-0 flex flex-wrap items-center gap-x-2 gap-y-2 border-t border-hairline bg-surface px-4 py-3 sm:gap-x-4"
  >
    <button
      type="button"
      class="cursor-pointer bg-ink px-3 py-1.5 font-semibold text-surface disabled:cursor-default disabled:opacity-40"
      disabled={!usable}
      onclick={() => apply(undefined)}
      >{out === "background" ? "Use this background" : "Use this colour"}</button
    >
    {#if next !== undefined}
      <button
        type="button"
        class="cursor-pointer border border-ink px-3 py-1.5 font-semibold disabled:cursor-default disabled:opacity-40"
        disabled={!usable}
        onclick={() => apply(next)}
        >Use it, then fill {swatches.findIndex((s) => s.id === next) + 1}</button
      >
    {/if}
    {#if editor.steps > before}
      <button
        type="button"
        class="cursor-pointer underline underline-offset-2"
        onclick={async () => {
          await go((await editor.undo()) ?? outId);
        }}>Undo</button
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
        onclick={() => change({})}>Reset settings</button
      >
    {/if}
  </footer>
</dialog>

<style>
  dialog::backdrop {
    background: color-mix(in oklab, var(--surface) 70%, transparent);
  }
</style>
