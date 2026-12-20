<script lang="ts">
  import Frame from "../../palette/Frame.svelte";
  import { palette } from "../../palette/palette.svelte";
  import Areas from "./Areas.svelte";
  import Bubbles from "./Bubbles.svelte";
  import {
    SECTORS,
    SEXES,
    buyers,
    loadOccupations,
    loadSectors,
    type Buyers,
    type Occupation,
    type Sector,
  } from "./data";
  import Plot from "./Plot.svelte";
  import Violins from "./Violins.svelte";

  const HEIGHT = 360;
</script>

<Frame
  figure
  title="Distributions"
  deck="Colours apart on violins, touching in a stack, and as bubbles from large to very small."
>
  <div class="grid gap-x-8 gap-y-10 lg:grid-cols-2">
    <Plot
      title="Pay across US metros, by occupation"
      note="Each violin is the spread of metros' mean annual wages, May 2025. The bar is the middle half, the line the median. BLS."
      load={loadOccupations()}
      height={HEIGHT}
    >
      {#snippet children(occupations: Occupation[])}
        <Violins {occupations} height={HEIGHT} />
      {/snippet}
    </Plot>
    <Plot
      title="US jobs in five sectors"
      note="Annual averages, stacked. BLS."
      key={SECTORS.map(({ name, slot }) => ({ name, colour: palette.colors[slot] }))}
      load={loadSectors()}
      height={HEIGHT}
    >
      {#snippet children(sectors: Sector[])}
        <Areas {sectors} height={HEIGHT} />
      {/snippet}
    </Plot>
    <div class="min-w-0 lg:col-span-2">
      <Plot
        title="Home buyers, by age and sex"
        note="One bubble per age band and sex, its area the number of home-purchase loans in 2025. Loans to a man and a woman together are left out. HMDA."
        key={SEXES.map(({ name, slot }) => ({ name, colour: palette.colors[slot] }))}
        load={Promise.resolve(buyers)}
        height={480}
      >
        {#snippet children(rows: readonly Buyers[])}
          <Bubbles buyers={rows} height={480} />
        {/snippet}
      </Plot>
    </div>
  </div>
</Frame>
