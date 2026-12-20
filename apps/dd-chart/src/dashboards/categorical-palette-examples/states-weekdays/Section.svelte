<script lang="ts">
  import Frame from "../../palette/Frame.svelte";
  import { YEAR, loadStates, loadWeekdays } from "./load";
  import StatesMap from "./StatesMap.svelte";
  import WeekdayBars from "./WeekdayBars.svelte";

  const states = loadStates();
  const weekdays = loadWeekdays();
</script>

{#snippet pending(text: string)}
  <p class="grid h-[340px] place-items-center text-sm">{text}</p>
{/snippet}
{#snippet failed(what: string, error: unknown)}
  <p class="on-white rounded px-2 py-1 text-sm text-red-700" role="alert">
    Could not read {what}: {error instanceof Error ? error.message : String(error)}
  </p>
{/snippet}

<Frame
  ground
  title="States and weekdays"
  deck="Five colours scattered over a map, where any two can be neighbours, and all seven on one row of bars."
>
  <div class="grid grid-cols-1 gap-x-10 gap-y-8 lg:grid-cols-[3fr_2fr]">
    <div class="min-w-0 space-y-3">
      <header>
        <h3 class="font-semibold">Software developers' median salary, modulo five</h3>
        <p class="text-sm">
          The remainder when each state's median in May {YEAR}, in tens of dollars, is divided by
          five. BLS rounds salaries to $10, so in single dollars every state would leave 0.
        </p>
      </header>
      {#await states}
        {@render pending("Reading the state salaries…")}
      {:then rows}
        <StatesMap states={rows} />
      {:catch error}
        {@render failed("the state salaries", error)}
      {/await}
    </div>
    <div class="min-w-0 space-y-3">
      <header>
        <h3 class="font-semibold">FRED series by weekday of release</h3>
        <p class="text-sm">
          Every series in FRED's catalog, counted on the weekday of its latest update.
        </p>
      </header>
      {#await weekdays}
        {@render pending("Reading FRED's catalog…")}
      {:then rows}
        <WeekdayBars weekdays={rows} />
      {:catch error}
        {@render failed("FRED's catalog", error)}
      {/await}
    </div>
  </div>
</Frame>
