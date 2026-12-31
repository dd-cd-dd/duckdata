<script lang="ts">
  // The branches of one entity, and in them its related entities, each of which opens into the same
  // again. Nested lists of buttons that say whether they are open: a branch, an address or an event,
  // an entity. The arrow keys that move between them are the Section's.
  import { tick } from "svelte";
  import { formatCount } from "../format";
  import {
    ABOUT,
    ABOUT_NAMES,
    TIES,
    TIE_NAMES,
    aboutSparql,
    colourOf,
    iriOf,
    predicateOf,
    tieSparql,
    type About,
    type Statement,
    type Tie,
  } from "./branches";
  import Self from "./Entity.svelte";
  import { FEW, haveNames } from "./load";
  import { linesOf, type Line } from "./shown";
  import Sparql from "./Sparql.svelte";
  import { FIRST, MORE, readEntity, readTie, toggle, type Tree } from "./tree.svelte";
  import { CURRENT, REASONS, objectOf, placeOf, say, standing } from "./words";

  let {
    tree,
    lei,
    path,
    onroot,
    wide = false,
  }: {
    tree: Tree;
    lei: string;
    /** Where it is in the tree. */
    path: string;
    /** Makes an entity the root. */
    onroot: (lei: string, name: string) => void;
    /** Its ties and its own rows side by side, where there is room. */
    wide?: boolean;
  } = $props();

  const ties = $derived(tree.ties.get(lei));
  const says = $derived(tree.says.get(lei));
  const tied = $derived(
    TIE_NAMES.map((tie) => ({
      tie,
      links: ties?.links.get(tie) ?? [],
      names: tie === "successor" ? (ties?.successorNames ?? []) : [],
    })).filter(({ links, names }) => links.length + names.length > 0),
  );

  /** An address, an event, a register entry or an exception, with what is stated of it. */
  interface Thing {
    readonly key: string;
    /** The predicate that leads to it; "" where the branch or the summary has said it. */
    readonly tag: string;
    readonly summary: string;
    readonly facts: readonly Statement[];
  }
  function thingsOf(branch: About, statements: readonly Statement[]): Thing[] {
    const about = (iri: string): Statement[] => statements.filter((s) => s.s === iri);
    if (branch === "exceptions")
      return [...new Set(statements.map((s) => s.s))].map((iri) => {
        const facts = about(iri);
        const reasons = facts
          .filter((s) => s.p === "gleif-repex:hasExceptionReason")
          .map((s) => {
            const meaning = REASONS.get(s.o.replace(/.*ExceptionReasonKind/, ""));
            return meaning === undefined ? say(s) : `${say(s)} (${meaning})`;
          });
        return {
          key: iri,
          tag: "",
          summary: `${iri.endsWith("-D") ? "Direct" : "Ultimate"} parent: ${reasons.join("; ")}`,
          facts,
        };
      });
    return statements
      .filter((s) => s.s === iriOf(lei) || s.s === `${iriOf(lei)}-LEI`)
      .map(({ p, o }) => {
        const facts = about(o);
        const says = (predicate: string): string => {
          const found = objectOf(facts, predicate);
          return found === "" ? "" : say({ p: predicate, o: found });
        };
        const lines = facts.filter((s) => s.p.includes("AddressLine")).map((s) => s.o);
        const status = says("gleif-base:hasEventStatus");
        return {
          key: `${p} ${o}`,
          tag: branch === "events" ? "" : p,
          summary:
            branch === "events"
              ? `${[says("gleif-base:hasEffectiveDate"), says("gleif-base:hasEventKind")].filter((t) => t !== "").join(": ")}${status === "Completed" ? "" : `, ${status.toLowerCase()}`}`
              : branch === "registers"
                ? `${says("gleif-L1:hasEntityID")} in ${says("gleif-L1:hasRegisteredAuthority")}`
                : [
                    ...lines,
                    // Most give the house number again by itself.
                    ...facts
                      .filter((s) => /Number|Routing/.test(s.p))
                      .map((s) => s.o)
                      .filter((part) => !lines.some((line) => line.includes(part))),
                    [says("gleif-base:hasPostalCode"), says("gleif-base:hasCity")]
                      .filter((t) => t !== "")
                      .join(" "),
                    says("gleif-base:hasCountry"),
                  ]
                    .filter((t) => t !== "")
                    .join(", "),
          facts,
        };
      });
  }
</script>

{#snippet twisty(open: boolean)}
  <svg
    viewBox="0 0 10 10"
    class={["mt-1.5 size-2.5 shrink-0 self-start transition-transform", open && "rotate-90"]}
    aria-hidden="true"><path d="M2.5 1 L8 5 L2.5 9 Z" fill="currentColor" /></svg
  >
{/snippet}

<!-- A prefixed name, its prefix fainter, that may break after the colon. -->
{#snippet predicate(name: string)}
  <span class="font-mono text-[11px] break-words"
    ><span class="text-secondary">{name.slice(0, name.indexOf(":") + 1)}</span><wbr />{name.slice(
      name.indexOf(":") + 1,
    )}</span
  >
{/snippet}

{#snippet failure(at: string, read: () => Promise<void>)}
  <p class="on-white my-1 w-max max-w-full rounded px-2 py-1 text-xs text-red-700">
    Could not read this: {tree.failed.get(at)}
    <button
      type="button"
      class="cursor-pointer underline"
      onclick={() => {
        read().catch(() => undefined);
      }}>Try again</button
    >
  </p>
{/snippet}

{#snippet leaf(statement: Statement)}
  <li class="leaf">
    {@render predicate(statement.p)}
    {#if statement.p === "gleif-L1:hasManagingLOU"}
      {@const issuer = statement.o.slice(-20)}
      {@const name = tree.related.get(issuer)?.name ?? issuer}
      <span>{name} {@render go(issuer, name)}</span>
    {:else}
      <span class="break-words">{say(statement)}</span>
    {/if}
  </li>
{/snippet}

{#snippet go(to: string, name: string)}
  <button
    type="button"
    class="cursor-pointer rounded px-1 py-0.5 text-xs text-secondary underline hover:text-ink"
    aria-label="Open {name} as the root"
    onclick={() => {
      onroot(to, name);
    }}>Open</button
  >
{/snippet}

{#snippet entity(tie: Tie, { status, there }: Line, at: string)}
  {@const open = tree.open.has(at)}
  {@const current = CURRENT.test(there.registration)}
  <li>
    <div class="hang flex flex-wrap items-baseline gap-x-2 rounded hover:bg-wash">
      <button
        type="button"
        data-twisty
        aria-expanded={open}
        disabled={there.name === ""}
        class="inline-flex min-w-0 cursor-pointer items-baseline gap-1.5 py-0.5 text-left disabled:cursor-default"
        onclick={() => {
          toggle(tree, at, () => readEntity(tree, at, there.lei));
        }}
      >
        <!-- One that is not in the register has nothing to open, and keeps the place of its triangle. -->
        <span class={["inline-flex", there.name === "" && "invisible"]}>{@render twisty(open)}</span
        >
        <span
          class="mt-1.5 inline-block size-2.5 shrink-0 self-start rounded-full border-2"
          style:border-color={colourOf(tie)}
          style:background-color={current ? colourOf(tie) : "transparent"}
        ></span>
        <span class="min-w-0 break-words">{there.name === "" ? there.lei : there.name}</span>
      </button>
      <span class="text-xs text-secondary">
        {[
          there.name === "" ? "not in the register" : "",
          there.name === "" ? "" : placeOf(there.jurisdiction),
          there.name === "" || there.registration.endsWith("Issued")
            ? ""
            : standing(there.registration),
          status.endsWith("Active") || status === ""
            ? ""
            : status.endsWith("Inactive")
              ? "tie ended"
              : "tie of no status",
          path.split("/").includes(there.lei) ? "also above" : "",
        ]
          .filter((text) => text !== "")
          .join(" · ")}
      </span>
      {#if there.name !== ""}
        <span class="whitespace-nowrap"
          ><span class="font-mono text-[11px] text-secondary">{there.lei}</span>
          {@render go(there.lei, there.name)}</span
        >
      {/if}
    </div>
    {#if open}
      <div class="limb">
        <Self {tree} lei={there.lei} path={at} {onroot} />
      </div>
    {/if}
  </li>
{/snippet}

{#snippet branch(
  at: string,
  label: string,
  term: string,
  count?: number,
  read?: () => Promise<void>,
)}
  <button
    type="button"
    data-twisty
    aria-expanded={tree.open.has(at)}
    class="branch flex w-full cursor-pointer flex-wrap items-baseline gap-x-1.5 rounded py-0.5 text-left hover:bg-wash"
    onclick={() => {
      toggle(tree, at, read);
    }}
  >
    {@render twisty(tree.open.has(at))}
    <span class="font-semibold">{label}</span>
    {#if count !== undefined}
      <span class="tabular-nums">{formatCount(count)}</span>
    {/if}
    {@render predicate(term)}
  </button>
{/snippet}

<div class={["font-chart text-sm", wide && "grid gap-x-8 gap-y-4 min-[900px]:grid-cols-2"]}>
  <div class="min-w-0">
    {#if wide}
      <h4 class="mb-1 text-xs font-semibold tracking-wider text-secondary uppercase">
        Its ties to other entities
      </h4>
    {/if}
    {#if ties === undefined}
      {#if !tree.failed.has(path)}<p class="py-0.5 text-xs text-secondary">
          Reading its ties…
        </p>{/if}
    {:else if tied.length === 0}
      <p class="py-0.5 text-secondary">It names no other entity, and none names it.</p>
    {:else}
      <ul>
        {#each tied as { tie, links, names } (tie)}
          {@const at = `${path}/${tie}`}
          {@const { label } = TIES[tie]}
          {@const read = () => readTie(tree, at, lei, tie)}
          {@const lines = linesOf(tree, lei, tie)}
          {@const drawn = tree.drawn.get(at) ?? FIRST}
          <li>
            {@render branch(at, label, predicateOf(tie), links.length + names.length, read)}
            {#if tree.open.has(at)}
              <div class="limb">
                <Sparql query={tieSparql(tie, lei)} of={label} />
                {#if tree.failed.has(at)}
                  {@render failure(at, read)}
                {:else if lines === undefined}
                  <p class="py-0.5 text-xs text-secondary" role="status">
                    {links.length > FEW && !haveNames()
                      ? "Reading every legal name in the register, some 75 MB, this once…"
                      : "Reading the names…"}
                  </p>
                {:else}
                  <ul>
                    {#each lines.slice(0, drawn) as line (line.there.lei)}
                      {@render entity(tie, line, `${at}/${line.there.lei}`)}
                    {/each}
                    {#each names as name (name)}
                      <li class="leaf">
                        {@render predicate("gleif-base:hasSuccessorName")}
                        <span class="break-words">{name}</span>
                      </li>
                    {/each}
                  </ul>
                  {#if lines.length > drawn}
                    <p class="py-1 text-xs">
                      <button
                        type="button"
                        class="cursor-pointer rounded border border-axis px-2 py-0.5 hover:border-ink"
                        onclick={async (event) => {
                          const list = event.currentTarget
                            .closest("div")
                            ?.querySelector(":scope > ul");
                          const next = drawn;
                          tree.drawn.set(at, next + MORE);
                          await tick();
                          // On to the first of the new ones: the button may be gone.
                          list?.children[next]?.querySelector("button")?.focus();
                        }}>Show {formatCount(Math.min(MORE, lines.length - drawn))} more</button
                      >
                      <span class="ml-1 text-secondary"
                        >{formatCount(drawn)} of {formatCount(lines.length)} shown, by name</span
                      >
                    </p>
                  {/if}
                {/if}
              </div>
            {/if}
          </li>
        {/each}
      </ul>
    {/if}
  </div>

  <div class="min-w-0">
    {#if wide}
      <h4 class="mb-1 text-xs font-semibold tracking-wider text-secondary uppercase">
        What is recorded of it
      </h4>
    {/if}
    {#if says === undefined}
      {#if tree.failed.has(path)}
        {@render failure(path, () => readEntity(tree, path, lei))}
      {:else}
        <p class="py-0.5 text-xs text-secondary" role="status">Reading what is recorded of it…</p>
      {/if}
    {:else}
      <ul>
        {#each ABOUT_NAMES as name (name)}
          {@const at = `${path}/${name}`}
          {@const statements = says.get(name) ?? []}
          {@const { label, predicate: term } = ABOUT[name]}
          {@const plain = name === "names" || name === "entity" || name === "record"}
          {@const things = plain ? [] : thingsOf(name, statements)}
          {#if statements.length > 0}
            <li>
              {@render branch(
                at,
                label,
                term,
                name === "names" ? statements.length : plain ? undefined : things.length,
              )}
              {#if tree.open.has(at)}
                <div class="limb">
                  <Sparql query={aboutSparql(name, lei)} of={label} />
                  <ul>
                    {#if plain}
                      {#each statements as statement (`${statement.p} ${statement.o}`)}
                        {@render leaf(statement)}
                      {/each}
                    {/if}
                    {#each things as thing (thing.key)}
                      {@const node = `${at}/${thing.key}`}
                      <li>
                        <button
                          type="button"
                          data-twisty
                          aria-expanded={tree.open.has(node)}
                          class="flex w-full cursor-pointer items-baseline gap-1.5 rounded py-0.5 text-left hover:bg-wash"
                          onclick={() => {
                            toggle(tree, node);
                          }}
                        >
                          {@render twisty(tree.open.has(node))}
                          <span class="min-w-0 break-words">
                            {thing.summary}
                            {#if thing.tag !== ""}<span class="ml-1"
                                >{@render predicate(thing.tag)}</span
                              >{/if}
                          </span>
                        </button>
                        {#if tree.open.has(node)}
                          <ul class="limb">
                            {#each thing.facts as fact (`${fact.p} ${fact.o}`)}
                              {@render leaf(fact)}
                            {/each}
                          </ul>
                        {/if}
                      </li>
                    {/each}
                  </ul>
                </div>
              {/if}
            </li>
          {/if}
        {/each}
      </ul>
    {/if}
  </div>
</div>

<style>
  @layer components {
    /* What a node opens to: indented from a line that comes down from its triangle. */
    .limb {
      container-type: inline-size;
      margin-left: 0.3rem;
      border-left: 1px solid var(--ink-hairline);
      padding-left: 0.7rem;
      padding-bottom: 0.25rem;
    }
    /* What does not fit beside a name goes under it, and not under its triangle. */
    .hang {
      padding-left: 2rem;
    }
    .hang > :first-child {
      margin-left: -2rem;
    }
    .branch {
      padding-left: 1rem;
    }
    .branch > :first-child {
      margin-left: -1rem;
    }
    .leaf {
      display: grid;
      column-gap: 0.75rem;
      align-items: baseline;
      padding-bottom: 0.375rem;
      line-height: 1.3;
    }
    @container (min-width: 27rem) {
      .leaf {
        padding: 0.125rem 0;
        grid-template-columns: 15.5rem minmax(0, 1fr);
      }
    }
    button:focus-visible {
      outline: 2px solid var(--ink);
      outline-offset: 1px;
    }
  }
</style>
