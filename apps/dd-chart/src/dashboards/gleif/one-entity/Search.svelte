<script lang="ts">
  // A search over every name in the register, as a combobox: a query runs when it is sent, or after a
  // pause in typing, and an answer that comes after a newer question is dropped. The names are read
  // at the first search, and not before.
  import { tick } from "svelte";
  import { formatCount, plural } from "../format";
  import { SHOWN, haveNames, isLei, search, type Hits } from "./load";
  import { placeOf, standing } from "./words";

  let { onpick }: { onpick: (lei: string, name: string) => void } = $props();

  const id = $props.id();
  /** Long enough that a word is not searched for letter by letter. */
  const PAUSE = 450;
  let text = $state("");
  let found = $state.raw<Hits>();
  /** What the line under the box says while there is no answer: what is being read, or why not. */
  let message = $state("");
  let open = $state(false);
  const listed = $derived(open && found !== undefined && found.hits.length > 0);
  /** The option the arrow keys are on, -1 for none. */
  let active = $state(-1);
  let all = $state.raw<HTMLElement>();
  let box = $state.raw<HTMLInputElement>();
  let list = $state.raw<HTMLElement>();
  /** Whether the reader has gone on to something else: an answer then does not open over it. */
  let away = false;
  /** Of the questions asked, the latest: only its answer is shown. */
  let asked = 0;
  /** What is being searched for, "" for nothing. */
  let asking = "";
  let timer: ReturnType<typeof setTimeout> | undefined;

  const KINDS: ReadonlyMap<string, string> = new Map([
    ["PREVIOUS_LEGAL_NAME", "formerly"],
    ["TRADING_OR_OPERATING_NAME", "trading as"],
  ]);

  const tidy = (typed: string): string => typed.trim().replaceAll(/\s+/g, " ");

  async function ask(): Promise<void> {
    clearTimeout(timer);
    const wanted = tidy(text);
    if (wanted === "" || wanted === asking) return;
    if (found?.text === wanted) {
      active = -1;
      open = true;
      return;
    }
    const mine = ++asked;
    asking = wanted;
    message =
      haveNames() || isLei(wanted.toUpperCase())
        ? "Searching…"
        : "Reading every name in the register, some 95 MB, this once…";
    try {
      const hits = await search(wanted);
      if (mine !== asked) return;
      found = hits;
      message = "";
      active = -1;
      open = !away;
    } catch (error: unknown) {
      if (mine === asked) message = `Could not search: ${String(error)}`;
    } finally {
      if (mine === asked) asking = "";
    }
  }

  function pick(at: number): void {
    const hit = found?.hits[at];
    if (hit === undefined) return;
    open = false;
    // The entity takes the focus once it is read, and a phone puts its keyboard away.
    box?.blur();
    onpick(hit.lei, hit.name);
  }

  async function move(to: number): Promise<void> {
    const count = found?.hits.length ?? 0;
    if (count === 0) return;
    box?.focus();
    open = true;
    active = (to + count) % count;
    await tick();
    list?.children[active]?.scrollIntoView({ block: "nearest" });
  }

  /** The keys of the box and of its button. */
  function steer(event: KeyboardEvent): void {
    if (event.isComposing) return;
    if (event.key === "ArrowDown") void move(open ? active + 1 : 0);
    else if (event.key === "ArrowUp") void move(open && active >= 0 ? active - 1 : -1);
    else if (event.key === "Escape" && open) open = false;
    else return;
    event.preventDefault();
  }
</script>

<!-- A press elsewhere need not take the focus: Safari gives a pressed button none. -->
<svelte:window
  onpointerdown={({ target }) => {
    if (target instanceof Node && all?.contains(target)) return;
    open = false;
    away = true;
  }}
/>

<search
  class="font-chart relative block max-w-3xl text-sm"
  bind:this={all}
  onfocusin={() => {
    away = false;
  }}
  onfocusout={({ relatedTarget, currentTarget }) => {
    if (relatedTarget instanceof Node && currentTarget.contains(relatedTarget)) return;
    open = false;
    away = relatedTarget !== null;
  }}
>
  <form
    onsubmit={(event) => {
      event.preventDefault();
      if (open && active >= 0) pick(active);
      else void ask();
    }}
  >
    <label for="{id}-box">Find an entity by any of its names, or by its LEI</label>
    <div class="mt-1 flex gap-2">
      <input
        id="{id}-box"
        type="search"
        class="min-w-0 flex-1 rounded border border-axis px-2 py-1.5 text-base sm:text-sm"
        role="combobox"
        autocomplete="off"
        autocapitalize="off"
        spellcheck="false"
        maxlength="200"
        aria-autocomplete="list"
        aria-expanded={listed}
        aria-controls="{id}-list"
        aria-activedescendant={listed && active >= 0 ? `${id}-${String(active)}` : undefined}
        bind:this={box}
        bind:value={text}
        oninput={() => {
          // Whatever is still being read answers another question than this one.
          asked++;
          asking = "";
          open = false;
          if (found?.text !== tidy(text)) found = undefined;
          message = "";
          clearTimeout(timer);
          // Two letters match half a million names, but two characters can be a whole Chinese one.
          if (text.trim().length >= 3 || /[\u{250}-\u{10ffff}]{2}/u.test(text))
            timer = setTimeout(() => void ask(), PAUSE);
        }}
        onkeydown={steer}
      />
      <button
        type="submit"
        class="cursor-pointer rounded border border-ink px-3 py-1.5 hover:bg-wash"
        onkeydown={steer}>Search</button
      >
    </div>
  </form>
  <p class="mt-1 min-h-4 text-xs text-secondary" role="status">
    {#if message !== ""}
      {message}
    {:else if found !== undefined}
      {found.total === 0
        ? isLei(found.text.toUpperCase())
          ? `No entity has the LEI ${found.text.toUpperCase()}`
          : `No name in the register has “${found.text}” in it`
        : `${plural(found.total, "entity matches", "entities match")}${found.total > SHOWN ? `; the ${formatCount(SHOWN)} nearest are listed` : ""}`}
    {:else}
      Legal, former, trading and translated names, whatever their case and accents
    {/if}
  </p>
  <!-- The box keeps focus: aria-activedescendant says which option the arrow keys are on. -->
  <ul
    bind:this={list}
    id="{id}-list"
    role="listbox"
    aria-label="Entities found"
    hidden={!listed}
    class="on-white absolute inset-x-0 z-20 max-h-96 overflow-y-auto rounded border border-axis"
  >
    {#each found?.hits ?? [] as hit, i (hit.lei)}
      <!-- The keys are the box's; a press must not take the focus from it. -->
      <!-- svelte-ignore a11y_click_events_have_key_events -->
      <li
        id="{id}-{i}"
        role="option"
        aria-selected={i === active}
        class={[
          "cursor-pointer border-b border-hairline px-2.5 py-1.5 last:border-b-0 hover:bg-wash",
          i === active && "bg-track",
        ]}
        onmousedown={(event) => {
          event.preventDefault();
        }}
        onclick={() => {
          pick(i);
        }}
      >
        <span class="block font-semibold break-words">{hit.name}</span>
        {#if hit.other !== ""}
          <span class="block text-xs break-words"
            >{KINDS.get(hit.kind) ?? "also written"} {hit.other}</span
          >
        {/if}
        <span class="block text-xs text-secondary">
          {placeOf(hit.jurisdiction)} · {standing(hit.registration)} ·
          <span class="font-mono text-[11px]">{hit.lei}</span>
        </span>
      </li>
    {/each}
  </ul>
</search>
