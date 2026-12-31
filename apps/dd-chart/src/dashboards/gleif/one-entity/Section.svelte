<script lang="ts">
  // One entity of the register with what is stated of it, to walk from entity to entity by the
  // ties between them. Everything it shows is a statement of the graph that gleif.ttl makes of the
  // tables, so each branch can give the SPARQL that asks for it.
  import { COLOUR } from "../data";
  import { formatCount, plural } from "../format";
  import Frame from "../Frame.svelte";
  import Key, { type KeyItem } from "../Key.svelte";
  import TableView from "../TableView.svelte";
  import { PREFIXES, TIES, shorten } from "./branches";
  import Entity from "./Entity.svelte";
  import type { Ties } from "./load";
  import Search from "./Search.svelte";
  import { shownStatements } from "./shown";
  import { openRoot, plant } from "./tree.svelte";
  import { placeOf, standing } from "./words";

  let { position }: { position: number } = $props();

  /**
   * The entity shown first: a bank with two parents, a former name, branches and children, that took
   * the place of others. It needs none of the large columns.
   */
  const START = { lei: "F0HUI1NY1AZMJMD8LP67", name: "HSBC CONTINENTAL EUROPE" } as const;

  const tree = plant();
  const first = openRoot(tree, START.lei);
  let load = $state.raw(first);
  /** From the first entity to the one shown. */
  let trail = $state.raw<readonly { readonly lei: string; readonly name: string }[]>([START]);
  /** Whether the reader has gone to another entity, whose heading then takes the focus. */
  let moved = false;

  function go(lei: string, name: string): void {
    const before = trail.findIndex((step) => step.lei === lei);
    trail = before < 0 ? [...trail, { lei, name }] : trail.slice(0, before + 1);
    moved = true;
    load = openRoot(tree, lei);
    entitle(load, lei);
  }
  /** The title follows once the entity is read, or cannot be; an answer for one left behind is dropped. */
  function entitle(read: Promise<string>, lei: string): void {
    const settle = (): void => {
      if (load === read) shown = lei;
    };
    read.then(settle, settle);
  }

  /** How many other entities it is tied to, and how many of them are under it. */
  function count(lei: string, ties: Ties): { all: number; under: number } {
    const others = (under: boolean): number =>
      new Set(
        [...ties.links]
          .filter(([tie]) => !under || (!TIES[tie].up && tie !== "replaced"))
          .flatMap(([, links]) => links.map((link) => link.lei))
          .filter((other) => other !== lei),
      ).size;
    return { all: others(false), under: others(true) };
  }
  /** A title of 95 characters at most, of a name that may have 500, brackets and colons. */
  function headline(name: string, { all, under }: { all: number; under: number }): string {
    const share =
      all === 0 || (all === 1 && under === 0)
        ? ""
        : all === 1
          ? ", which is under it"
          : `, ${under === 0 ? "none" : under === all ? "all" : formatCount(under)} of them under it`;
    const rest = ` is tied to ${plural(all, "other entity", "other entities")}${share}`;
    const plain = name.replaceAll(/\s*[([:;]\s*/g, ", ").replaceAll(/[)\]]|^[, ]+/g, "");
    const room = 95 - rest.length;
    return `${plain.length > room ? `${plain.slice(0, room - 1).trimEnd()}…` : plain}${rest}`;
  }
  /** The entity of the title; "" until the first is read. */
  let shown = $state("");
  entitle(first, START.lei);
  // Of the first entity, the numbers of the data of 30 December 2026 until it is read; of one that
  // cannot be read, none.
  const title = $derived.by(() => {
    if (shown === "") return headline(START.name, { all: 26, under: 22 });
    const name =
      tree.related.get(shown)?.name ?? trail.find((step) => step.lei === shown)?.name ?? shown;
    const ties = tree.ties.get(shown);
    return ties === undefined
      ? `What the register states of ${name}`.slice(0, 95)
      : headline(name, count(shown, ties));
  });

  const KEY = [
    {
      label: "Parent, child or branch",
      colour: COLOUR.parent,
      gloss:
        "One takes the other into its accounts, or, for a branch and its head office, both are one legal person",
    },
    {
      label: "Fund tie",
      colour: COLOUR.fund,
      gloss: "A fund and its manager, its umbrella or the master fund it feeds",
    },
    {
      label: "Successor",
      colour: COLOUR.entity,
      gloss: "One took the place of the other, by a merger or otherwise",
    },
    {
      label: "LEI not current",
      colour: COLOUR.context,
      mark: "ring",
      gloss: "Lapsed, retired, annulled or a duplicate: the ring has the colour of its tie",
    },
  ] as const satisfies readonly KeyItem[];

  /** Up and down go through the triangles in view; right opens and left closes, or goes out one. */
  function steer(event: KeyboardEvent & { currentTarget: HTMLElement }): void {
    const { target, key } = event;
    if (!(target instanceof HTMLElement) || target.dataset["twisty"] === undefined) return;
    const all = [...event.currentTarget.querySelectorAll<HTMLElement>("[data-twisty]:enabled")];
    const at = all.indexOf(target);
    const open = target.getAttribute("aria-expanded") === "true";
    if (key === "ArrowDown") all[at + 1]?.focus();
    else if (key === "ArrowUp") all[at - 1]?.focus();
    else if (key === "ArrowRight" && open) all[at + 1]?.focus();
    else if (key === "ArrowRight") target.click();
    else if (key === "ArrowLeft" && open) target.click();
    else if (key === "ArrowLeft")
      target
        .closest("li")
        ?.parentElement?.closest("li")
        ?.querySelector<HTMLElement>("[data-twisty]")
        ?.focus();
    else return;
    event.preventDefault();
  }
</script>

<!-- The height is the first entity's: two columns side by side, under each other to 900 px, and each
     statement on two lines to 500. -->
<Frame
  kind="gleif"
  {position}
  {title}
  deck="What the register states of one entity, as a tree: open a branch for its statements and the SPARQL that asks for them, or another entity for its own branches."
  {load}
  what="one entity and its ties"
  height="max(clamp(663px, calc((900px - 100vw) * 1000), 1049px), clamp(0px, calc((500px - 100vw) * 1000), 1462px))"
  note="Children are the entities that name it as their parent, so one without an LEI is missing. A branch with nothing in it is left out, and only those of the top entity open by themselves: some entities are each other's parents."
>
  {#snippet controls()}
    <Search onpick={go} />
    {#if trail.length > 1}
      <nav aria-label="Entities opened" class="font-chart text-xs">
        <ol class="flex flex-wrap items-baseline gap-x-1.5 gap-y-0.5">
          {#each trail as step, i (step.lei)}
            <li class="flex min-w-0 items-baseline gap-x-1.5">
              {#if i > 0}<span class="text-secondary" aria-hidden="true">›</span>{/if}
              {#if i < trail.length - 1}
                <button
                  type="button"
                  class="max-w-64 cursor-pointer truncate underline"
                  title={step.name}
                  onclick={() => {
                    go(step.lei, step.name);
                  }}>{step.name === "" ? step.lei : step.name}</button
                >
              {:else}
                <span class="max-w-64 truncate" aria-current="page" title={step.name}
                  >{step.name === "" ? step.lei : step.name}</span
                >
              {/if}
            </li>
          {/each}
        </ol>
      </nav>
    {/if}
  {/snippet}
  {#snippet children(lei: string)}
    {@const self = tree.related.get(lei)}
    <Key items={KEY} mark="dot" label="What ties the entity of a dot to the one above it" />
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="space-y-2" onkeydown={steer}>
      {#key lei}
        <!-- Focus goes with the reader to a new root, and with it the page's scroll. -->
        <div
          class="font-chart scroll-mt-4 outline-none"
          tabindex="-1"
          {@attach (node: HTMLElement) => {
            // Not from a box the reader has gone on typing in.
            if (moved && !(document.activeElement instanceof HTMLInputElement)) node.focus();
          }}
        >
          <p class="text-base font-semibold break-words">{self?.name}</p>
          <p class="text-xs text-secondary">
            {placeOf(self?.jurisdiction ?? "")} · {standing(self?.registration ?? "")} ·
            <span class="font-mono text-[11px]">{lei}</span>
          </p>
        </div>
        <Entity {tree} {lei} path={lei} onroot={go} wide />
      {/key}
    </div>
  {/snippet}
  {#snippet table(lei: string)}
    {@const statements = shownStatements(tree, lei, lei)}
    <TableView
      summary={plural(statements.length, "statement")}
      caption="Every statement in the branches that are open above, those of a long list as far as it is drawn. Dates and times are as the graph has them, in UTC."
      detail={[
        `What the prefixes stand for: ${Object.entries(PREFIXES)
          .map(([prefix, iri]) => `${prefix}: ${iri}`)
          .join(", ")}.`,
      ]}
    >
      <thead>
        <tr>
          <th class="text-left">Subject</th>
          <th class="text-left">Predicate</th>
          <th class="text-left">Object</th>
        </tr>
      </thead>
      <tbody>
        {#each statements as { s, p, o } (`${s} ${p} ${o}`)}
          <tr class="align-baseline">
            <td class="pr-4 font-mono text-[11px]">{shorten(s)}</td>
            <td class="pr-4 text-left font-mono text-[11px]">{p}</td>
            <td class="min-w-48 text-left">{shorten(o)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
