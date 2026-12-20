<script lang="ts">
  import { seven, type Hex } from "../../palette/colour";
  import Frame from "../../palette/Frame.svelte";
  import { editor } from "../../palette/palette.svelte";
  import Amount from "../solver/Amount.svelte";
  import Figures from "./Figures.svelte";
  import { NAMES, STARTING, standing, type Standing } from "./figures";
  import { LOOSEST, SETTINGS, type Answer, type Question, type Settings } from "./solve";
  import { openTuner, type Tuner } from "./tuner";

  // Small changes to the palette as it is, worked out again at every change of it or of the settings.
  // The palette itself changes only with "Apply".
  let settings = $state.raw<Settings>(STARTING);
  /** What was ticked or unticked here, by swatch. The rest are tuned unless they are locked. */
  let chosen = $state.raw<ReadonlyMap<number | "page", boolean>>(new Map());

  const swatches = $derived(editor.swatches);
  const question = $derived<Question>({
    page: { hex: editor.page, tuned: chosen.get("page") ?? true },
    colours: swatches.map(({ id, hex, locked }) => ({ hex, tuned: chosen.get(id) ?? !locked })),
    settings,
  });

  let tuner = $state.raw<Tuner>();
  let last = $state.raw<{ readonly question: Question; readonly answer: Answer | "failed" }>();
  $effect(() => {
    const opened = openTuner();
    tuner = opened;
    return opened.close;
  });
  $effect(() => {
    const asked = question;
    tuner?.ask(asked, (answer) => (last = { question: asked, answer }));
  });

  const answer = $derived(last?.question === question ? last.answer : undefined);
  const before = $derived(
    standing(
      editor.page,
      swatches.map((s) => s.hex),
      settings,
    ),
  );
  /** While the next is worked out, the last palette found stays in sight if it began from the same. */
  const after = $derived.by((): Standing => {
    const found = last?.answer;
    if (last === undefined || found === undefined || found === "failed" || found.kind === "none")
      return before;
    const same = (a: readonly { readonly hex: Hex }[], b: readonly { readonly hex: Hex }[]) =>
      a.every(({ hex }, i) => hex === b[i]?.hex);
    return same(
      [last.question.page, ...last.question.colours],
      [question.page, ...question.colours],
    )
      ? standing(found.tuned.page, found.tuned.colours, settings)
      : before;
  });

  const changed = $derived(
    after.page !== before.page ||
      after.colours.some(({ hex }, i) => hex !== before.colours[i]?.hex),
  );
  const usable = $derived(
    changed && answer !== undefined && answer !== "failed" && answer.kind === "found",
  );
  const none = $derived(!question.page.tuned && question.colours.every(({ tuned }) => !tuned));

  const list = new Intl.ListFormat("en-GB");
  const number = new Intl.NumberFormat("en-GB", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
  const percent = (mean: number, from: number): string => {
    const by = (100 * (mean - from)) / from;
    const text = Math.abs(by).toFixed(1);
    return Number(text) === 0 ? "0%" : `${by < 0 ? "−" : "+"}${text}%`;
  };
  const pairs = (of: Standing["pairs"]): string =>
    list.format(of.map(({ a, b }) => `${String(a + 1)}–${String(b + 1)}`));
  const places = (of: readonly number[]): string =>
    `${of.length === 1 ? "colour" : "colours"} ${list.format(of.map((i) => String(i + 1)))}`;

  /** The limits the palette breaks as it is. */
  const broken = $derived(
    [
      ...before.colours.flatMap(({ fromPage }, i) =>
        fromPage.state === "broken"
          ? [`colour ${String(i + 1)} is ${fromPage.value.toFixed(2)} from the background`]
          : [],
      ),
      ...before.pairs.flatMap(({ a, b, state, value }) =>
        state === "broken"
          ? [`${String(a + 1)} and ${String(b + 1)} are ${value.toFixed(2)} apart`]
          : [],
      ),
    ].join("; "),
  );
  /** What is at its limit in the palette found. */
  const tight = $derived({
    page: after.colours.flatMap(({ fromPage }, i) => (fromPage.state === "tight" ? [i] : [])),
    pairs: after.pairs.filter(({ state }) => state === "tight"),
  });

  const status = $derived.by((): string => {
    if (none) return "Nothing is ticked, so nothing can change.";
    if (answer === undefined) return "Working it out…";
    if (answer === "failed") return "The search failed. Change a setting to try again.";
    if (answer.kind === "none") {
      if (!answer.proven)
        return "None found in the time there was. There are too many colours in these ranges to rule one out.";
      const why = answer.stuck.map(({ colour, from, most }) =>
        from === "page"
          ? `colour ${String(colour + 1)} gets no further than ${most.toFixed(2)} from the background`
          : `${String(from + 1)} and ${String(colour + 1)} get no further apart than ${most.toFixed(2)}`,
      );
      return `No palette within these ranges keeps both limits${
        why.length > 0
          ? `: ${why.join("; ")}.`
          : answer.crowd.length > 0
            ? `. Each limit can be kept by itself, but not all of them by ${places(answer.crowd)} at once.`
            : "."
      }`;
    }
    if (answer.standing === "searching") return "The best so far. Going through the rest…";
    if (answer.standing === "unproven")
      return "The best found. These ranges hold too many colours to try them all, so a slightly better one may exist.";
    return changed
      ? "Proven best: no other colours a screen shows within these ranges do better."
      : "Proven best as it is: nothing within these ranges does better.";
  });

  /** How many steps could be undone once "Apply" was pressed, until something else changes a colour. */
  let applied = $state<number>();
  function apply(): void {
    if (!usable) return;
    editor.recolour(after.page, seven(after.colours.map(({ hex }) => hex)));
    applied = editor.steps;
  }
  const change = (to: Partial<Settings>) => (settings = { ...settings, ...to });
</script>

<Frame
  title="Fine-tune"
  deck="Small changes that bring the colours closer to the background, and the background to them, while every colour stays far enough from it and from the others. ΔE is CIEDE2000. Nothing changes until you apply it."
>
  <div class="grid grid-cols-1 gap-x-10 gap-y-6 text-sm lg:grid-cols-[15rem_minmax(0,1fr)]">
    <div class="grid content-start gap-x-8 gap-y-5 sm:grid-cols-2 lg:grid-cols-1">
      <fieldset class="space-y-2">
        <legend class="mb-2 font-semibold">May move, either way</legend>
        {#each ["h", "c", "l"] as const as axis (axis)}
          <Amount
            name={NAMES[axis]}
            unit={axis === "h" ? "°" : ""}
            value={settings[axis]}
            max={LOOSEST[axis]}
            step={0.5}
            set={(value: number) => change({ [axis]: value })}
          />
        {/each}
      </fieldset>
      <fieldset class="space-y-2">
        <legend class="mb-2 font-semibold">Must stay more than</legend>
        {#each ["fromPage", "apart"] as const as limit (limit)}
          <Amount
            name={NAMES[limit]}
            unit="ΔE"
            value={settings[limit]}
            max={60}
            step={0.5}
            set={(value: number) => change({ [limit]: value })}
          />
        {/each}
        <button
          type="button"
          class={[
            "underline underline-offset-2",
            settings === STARTING ? "cursor-default opacity-40" : "cursor-pointer",
          ]}
          aria-disabled={settings === STARTING}
          onclick={() => (settings = STARTING)}>Reset the settings</button
        >
      </fieldset>
    </div>

    <div class="min-w-0 space-y-4">
      <div class="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <p>
          Mean squared ΔE to the background
          <span class="block text-2xl tabular-nums">
            {number.format(before.mean)} →
            {#if answer !== undefined && answer !== "failed" && answer.kind === "none"}
              <strong>none</strong>
            {:else}
              <strong>{number.format(after.mean)}</strong>
              <span class="text-base">{percent(after.mean, before.mean)}</span>
            {/if}
          </span>
        </p>
        <p class="flex items-center gap-4">
          {#if applied !== undefined && applied === editor.steps}
            <button
              type="button"
              class="cursor-pointer underline underline-offset-2"
              onclick={() => editor.undo()}>Undo</button
            >
          {/if}
          <!-- Not `disabled`, which would drop the focus when it is pressed. -->
          <button
            type="button"
            class={[
              "bg-ink px-4 py-1.5 font-semibold text-surface",
              usable ? "cursor-pointer" : "cursor-default opacity-40",
            ]}
            aria-disabled={!usable}
            onclick={apply}>Apply</button
          >
        </p>
      </div>
      <div class="min-h-10 space-y-1">
        <p role="status">{status}</p>
        {#if broken !== ""}<p>The palette as it is breaks a limit: {broken}.</p>{/if}
      </div>

      <Figures
        {before}
        {after}
        {question}
        ids={swatches.map(({ id }) => id)}
        ontune={(id: number | "page", tuned: boolean) =>
          (chosen = new Map([...chosen, [id, tuned]]))}
      />

      {#if answer !== undefined && answer !== "failed"}
        <div class="grid gap-x-8 gap-y-5 sm:grid-cols-2">
          {#if answer.kind === "found"}
            <section class="space-y-1">
              <h3 class="font-semibold">At a limit</h3>
              {#if tight.page.length === 0 && tight.pairs.length === 0}
                <p>No distance is, so the ranges alone hold the colours back.</p>
              {:else}
                <ul>
                  {#if tight.page.length > 0}
                    <li>{settings.fromPage} from the background: {places(tight.page)}</li>
                  {/if}
                  {#if tight.pairs.length > 0}
                    <li>{settings.apart} from each other: {pairs(tight.pairs)}</li>
                  {/if}
                </ul>
              {/if}
            </section>
          {/if}
          <section class="space-y-1">
            <h3 class="font-semibold">One step looser</h3>
            {#if answer.looser === undefined}
              <p>Working it out…</p>
            {:else}
              <ul class="space-y-0.5 tabular-nums">
                {#each answer.looser as { setting, value, mean } (setting)}
                  <li class="flex items-baseline gap-3">
                    <span class="min-w-0 flex-1">
                      {NAMES[setting]}
                      {SETTINGS.indexOf(setting) < 3 ? "±" : ""}{value}{setting === "h" ? "°" : ""}
                    </span>
                    <span>
                      {#if mean === undefined}
                        {answer.kind === "none" ? "none found" : "none better found"}
                      {:else if answer.kind === "none"}
                        {number.format(mean)}
                      {:else}
                        {number.format(mean)} ({percent(mean, after.mean)})
                      {/if}
                    </span>
                    <button
                      type="button"
                      class="cursor-pointer underline underline-offset-2"
                      aria-label="Loosen {NAMES[setting]} to {value}"
                      onclick={() => change({ [setting]: value })}>Loosen</button
                    >
                  </li>
                {/each}
              </ul>
            {/if}
          </section>
        </div>
      {/if}
    </div>
  </div>
</Frame>
