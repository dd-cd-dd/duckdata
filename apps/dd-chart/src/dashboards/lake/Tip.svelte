<script lang="ts">
  import type { Snippet } from "svelte";
  import { Tooltip } from "layerchart";
  import type { Paint } from "./palette";
  import Swatch from "./Swatch.svelte";
  import type { Fact } from "./ui";

  // The one tooltip body: name, what it is, its comment, its facts, then what a click does.
  let {
    title,
    paint,
    sub,
    comment = "",
    facts,
    strong = "",
    hint = "",
    children,
  }: {
    title: string;
    paint: Paint;
    sub: string;
    comment?: string;
    facts: readonly Fact[];
    strong?: string;
    hint?: string;
    children?: Snippet;
  } = $props();
</script>

<Tooltip.Header>
  <Swatch {paint} />
  <span class="font-mono text-[13px] font-semibold">{title}</span>
</Tooltip.Header>
<p class="max-w-sm font-chart text-xs wrap-break-word whitespace-normal text-secondary">{sub}</p>
{#if comment !== ""}
  <p class="mt-1 max-w-xs text-xs whitespace-normal">{comment}</p>
{/if}
{#if facts.length > 0}
  <Tooltip.List class="mt-1.5">
    {#each facts as fact (fact.label)}
      <Tooltip.Item
        label={fact.label}
        value={fact.value}
        valueAlign="right"
        classes={fact.label === strong
          ? { label: "font-semibold", value: "font-semibold tabular-nums" }
          : { value: "tabular-nums" }}
      />
    {/each}
  </Tooltip.List>
{/if}
{@render children?.()}
{#if hint !== ""}
  <p class="mt-1 text-xs text-secondary">{hint}</p>
{/if}
