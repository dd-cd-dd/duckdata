<script lang="ts">
  // One entity of the register with what is stated of it, to walk from entity to entity by the
  // ties between them. Everything it shows is a statement of the graph that gleif.ttl makes of the
  // tables, so each branch can give the SPARQL that asks for it.
  import { COLOUR } from "../data";
  import { formatCount, plural } from "../format";
  import Frame from "../Frame.svelte";
  import Key, { type KeyItem } from "../Key.svelte";
  import TableView from "../TableView.svelte";
  import { PREFIXES, TIES, shorten, type Tie } from "./branches";
  import Entity from "./Entity.svelte";
  import type { Link } from "./load";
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
  let load = $state.raw(openRoot(tree, START.lei));
  /** From the first entity to the one shown. */
  let trail = $state.raw<readonly { readonly lei: string; readonly name: string }[]>([START]);
  /** Whether the reader has gone to another entity, whose heading then takes the focus. */
  let moved = false;

  function go(lei: string, name: string): void {
    const before = trail.findIndex((step) => step.lei === lei);
    trail = before < 0 ? [...trail, { lei, name }] : trail.slice(0, before + 1);
    moved = true;
    load = openRoot(tree, lei);
  }
  /** Of the entity shown, which is the last one until a new one is read. */
  function title(lei?: string): string {
    const ties = lei === undefined ? undefined : tree.ties.get(lei);
    if (lei === undefined || ties === undefined) return "What the register states of one entity";
    const others = (links: readonly (readonly [Tie, readonly Link[]])[]): number =>
      new Set(links.flatMap(([, to]) => to.map((link) => link.lei)).filter((to) => to !== lei))
        .size;
    const all = others([...ties.links]);
    const under = others([...ties.links].filter(([tie]) => !TIES[tie].up && tie !== "replaced"));
    // Its name is whole in the heading below, and may have 300 characters.
    const name = (tree.related.get(lei)?.name ?? lei).replace(/^(.{59}).{2,}$/u, "$1…");
    return `${name} is tied to ${all === 0 ? "no other entity with an LEI" : plural(all, "other entity", "other entities")}${under === 0 ? "" : `, ${formatCount(under)} under it`}`;
  }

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
  {position}
  {title}
  deck="One entity's statements: open a heading for them and their SPARQL, or a related entity to go further."
  {load}
  what="one entity and its ties"
  height="max(clamp(663px, calc((900px - 100vw) * 1000), 1049px), clamp(0px, calc((500px - 100vw) * 1000), 1462px))"
  note="Children are the entities naming it as parent, so any without an LEI are missing."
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
                  }}>{step.name}</button
                >
              {:else}
                <span class="max-w-64 truncate" aria-current="page" title={step.name}
                  >{step.name}</span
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
            <td class="font-mono text-[11px] wrap-anywhere sm:pr-4">{shorten(s)}</td>
            <td class="text-left font-mono text-[11px] wrap-anywhere sm:pr-4">{p}</td>
            <td class="min-w-32 text-left wrap-anywhere sm:min-w-48">{shorten(o)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
