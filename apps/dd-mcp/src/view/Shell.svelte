<script lang="ts">
  // The frame every tool's View sits in, for each call the view has run: which tool, with what
  // (closed, so a chart's source does not push the chart away), how far it has got, its View or
  // why it has none, and exactly what Claude read of it. While a run waits on the data layer's
  // start-up, the step it is in is shown.
  import type { Readable } from "svelte/store";
  import type { Status } from "../data/client";
  import { count, told } from "../answer";
  import { panel } from "./panel.svelte";

  let { status }: { status: Readable<Status> } = $props();
  const STEPS = {
    engine: "loading DuckDB",
    extensions: "loading DuckDB's extensions",
    lake: "attaching the lake",
  } as const;
  /** Each argument with its value as text: a string as it is, anything else as JSON. */
  const entries = (args: unknown): [string, string][] =>
    typeof args === "object" && args !== null
      ? Object.entries(args).map(([key, value]) => [
          key,
          typeof value === "string" ? value : JSON.stringify(value),
        ])
      : [];
  /** The arguments on one line, where that is short enough to read at a glance. */
  const brief = (args: unknown): string => {
    const json = JSON.stringify(args);
    return json.length <= 100 && !json.includes("\\n") ? json : "";
  };
</script>

<main>
  {#if panel.calls.length === 0}
    <p class="note">{panel.note}</p>
  {/if}
  {#each panel.calls as call (call.id)}
    <article>
      <header>
        <h1>{call.title}</h1>
        <code>{call.name} {brief(call.args)}</code>
      </header>
      {#if brief(call.args) === "" && entries(call.args).length > 0}
        <details>
          <summary>Arguments</summary>
          <dl>
            {#each entries(call.args) as [key, value] (key)}
              <dt>{key}</dt>
              <dd><pre>{value}</pre></dd>
            {/each}
          </dl>
        </details>
      {/if}
      {#if call.state.kind === "running"}
        <p class="note" role="status">
          Running{$status.state === "starting" ? `, ${STEPS[$status.step]}` : ""}…{call.state
            .percent === undefined
            ? ""
            : ` ${String(Math.round(call.state.percent))}%`}
        </p>
      {:else if call.state.outcome.kind === "answered"}
        <section {@attach call.state.outcome.show}></section>
        <details>
          <summary>What Claude read ({count(call.state.outcome.text.length)} characters)</summary>
          <pre>{call.state.outcome.text}</pre>
        </details>
      {:else}
        <pre class="failed" role="alert">{told(
            call.name,
            call.state.outcome.kind,
            call.state.outcome.text,
          )}</pre>
      {/if}
    </article>
  {/each}
</main>

<style>
  :global(body) {
    margin: 0;
    font:
      14px/1.4 system-ui,
      sans-serif;
    color: CanvasText;
    background: Canvas;
  }
  main {
    padding: 12px 16px;
  }
  article + article {
    margin-top: 16px;
    padding-top: 12px;
    border-top: 1px solid color-mix(in srgb, GrayText 30%, transparent);
  }
  header {
    display: flex;
    gap: 12px;
    align-items: baseline;
  }
  h1 {
    font-size: 15px;
    margin: 0;
  }
  code {
    color: GrayText;
    overflow-wrap: anywhere;
  }
  summary {
    cursor: pointer;
    color: GrayText;
  }
  dt {
    font-family: monospace;
  }
  dd {
    margin: 0 0 6px 16px;
  }
  pre {
    margin: 4px 0;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    font-size: 12px;
  }
  .note {
    color: GrayText;
  }
  .failed {
    font-size: 14px;
    color: #b42318;
  }
</style>
