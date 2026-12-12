<script lang="ts">
  import { tick } from "svelte";
  import { focus } from "./focus.svelte";
  import { formatCount } from "./format";
  import type { Lake, LakeNode } from "./hierarchy";
  import Key from "./Key.svelte";
  import { nodeLine } from "./ui";

  // The sticky bar: the only path, the only search and the only colour key on the page.
  let { lake, at }: { lake: Lake; at: LakeNode } = $props();

  const listId = $props.id();
  const SECTIONS = [
    ["explorer", "Explorer"],
    ["size", "Size"],
    ["compression", "Compression"],
    ["files", "Files"],
  ] as const;

  /**
   * Every destination the search knows: each schema node and table by id, each column as
   * table.column (a node id wins over a column spelled the same way), with its own name.
   */
  const destinations: ReadonlyMap<
    string,
    { readonly id: string; readonly column: string; readonly name: string }
  > = $derived(
    new Map([
      ...lake.tables.flatMap((table) =>
        table.table.columns.map(
          (c) => [`${table.id}.${c.name}`, { id: table.id, column: c.name, name: c.name }] as const,
        ),
      ),
      ...[...lake.byId.values()]
        .filter((node) => node.id !== "")
        .map((node) => [node.id, { id: node.id, column: "", name: node.name }] as const),
    ]),
  );
  const column = $derived(at.level === "table" ? focus.column : "");
  const crumbs = $derived(
    at.path.map((name, i) => ({ name, id: at.path.slice(0, i + 1).join(".") })),
  );
  /** Why the last Enter in the search went nowhere; "" once the text changes. */
  let miss = $state("");

  function scrollTo(id: string) {
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    document
      .getElementById(id)
      ?.scrollIntoView({ block: "start", behavior: reduced ? "auto" : "smooth" });
  }

  /** Go to the destination the box names: a full key, or else the one thing with that bare name. */
  async function go(box: HTMLInputElement) {
    const text = box.value.trim();
    if (text === "") return;
    const named = [...destinations.values()].filter(
      (d) => d.name.toLowerCase() === text.toLowerCase(),
    );
    const target = destinations.get(text) ?? (named.length === 1 ? named[0] : undefined);
    if (target === undefined) {
      miss =
        named.length === 0
          ? `Nothing is named “${text}”`
          : `${formatCount(named.length)} matches for “${text}”: pick one from the list`;
      return;
    }
    miss = "";
    box.value = "";
    focus.set(target.id, target.column);
    // After the page has re-laid for the new focus, so the move starts from where it settles.
    await tick();
    if (target.column !== "") scrollTo("explorer");
  }
</script>

<!-- Two rows whose heights do not depend on the focus: the path (cut from the left when it is too
     long) and its facts, then the search, the key and the section jumps. -->
<div
  data-focus-bar
  class="sticky top-0 z-40 -mx-4 space-y-1.5 border-b border-[#e7e7e7] bg-white/95 px-4 py-2 backdrop-blur"
>
  <div class="flex items-baseline gap-x-4 text-sm whitespace-nowrap">
    <!-- rtl only to push overflow off the left edge, so the focused end of the path stays. -->
    <div class="min-w-0 overflow-hidden [direction:rtl]">
      <nav aria-label="Focus" class="inline-flex items-baseline gap-x-1.5 [direction:ltr]">
        {#snippet crumb(name: string, id: string, last: boolean)}
          {#if last}
            <span aria-current="location" class="font-mono text-[13px] font-semibold">{name}</span>
          {:else}
            <button
              type="button"
              class="cursor-pointer rounded px-0.5 font-mono text-[13px] hover:bg-[#f5f5f5] hover:underline"
              onclick={() => {
                focus.set(id);
              }}>{name}</button
            >
            <span aria-hidden="true" class="text-[#666]">›</span>
          {/if}
        {/snippet}
        {@render crumb("lake", "", crumbs.length === 0 && column === "")}
        {#each crumbs as c, i (c.id)}
          {@render crumb(c.name, c.id, i === crumbs.length - 1 && column === "")}
        {/each}
        {#if column !== ""}
          {@render crumb(column, at.id, true)}
        {/if}
      </nav>
    </div>
    <span class="shrink-0 text-xs text-[#666]">{nodeLine(at)}</span>
  </div>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-sm">
    <div class="relative">
      <input
        type="search"
        list={listId}
        placeholder="Find a dataset, table or column"
        aria-label="Find a dataset, table or column"
        aria-describedby={miss === "" ? undefined : `${listId}-miss`}
        class="w-64 rounded border border-[#c2c2c2] px-2 py-1 text-[13px] placeholder:text-[#666]"
        onkeydown={(e) => {
          if (e.key === "Enter") void go(e.currentTarget);
        }}
        oninput={(e) => {
          miss = "";
          // Picking a suggestion from the list arrives as a replacement, not typing: go at once.
          if (!(e instanceof InputEvent) || e.inputType === "insertReplacementText")
            void go(e.currentTarget);
        }}
        onblur={() => (miss = "")}
      />
      <!-- Over the page below rather than in the row, so a message never re-flows the bar. -->
      <p
        id="{listId}-miss"
        role="status"
        class={[
          "absolute top-full left-0 mt-1 rounded border border-[#e7e7e7] bg-white px-2 py-1 text-xs whitespace-nowrap text-[#666] shadow-sm",
          miss === "" && "hidden",
        ]}
      >
        {miss}
      </p>
    </div>
    <datalist id={listId}>
      {#each [...destinations.keys()] as key (key)}
        <option value={key}></option>
      {/each}
    </datalist>
    <!-- Below xl the key takes its own line, after the search and the jumps. -->
    <div class="order-last w-full xl:order-none xl:w-auto">
      <Key {lake} />
    </div>
    <nav aria-label="Sections" class="ml-auto flex gap-1">
      {#each SECTIONS as [id, label] (id)}
        <button
          type="button"
          class="cursor-pointer rounded px-2 py-0.5 hover:bg-[#f5f5f5]"
          onclick={() => {
            scrollTo(id);
          }}>{label}</button
        >
      {/each}
    </nav>
  </div>
</div>
