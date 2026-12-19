<script lang="ts">
  import chroma from "chroma-js";
  import { palette } from "../palette.svelte";

  // The palette in its order, in the formats iwanthue's page gives.
  const round = (values: readonly number[]) => values.map((v) => Math.round(v * 1000) / 1000 || 0);
  const FORMATS = {
    "HEX JSON": () => JSON.stringify(palette.colors),
    "RGB JSON": () => JSON.stringify(palette.colors.map((hex) => chroma(hex).rgb())),
    "HCL JSON": () => JSON.stringify(palette.colors.map((hex) => round(chroma(hex).hcl()))),
    "LAB JSON": () => JSON.stringify(palette.colors.map((hex) => round(chroma(hex).lab()))),
    "HEX list": () => palette.colors.join("\n"),
    "RGB list": () => palette.colors.map((hex) => chroma(hex).css()).join("\n"),
  } as const;

  let copied = $state<string>();
</script>

<details class="text-sm">
  <summary class="w-fit cursor-pointer">Copy the palette</summary>
  <dl class="mt-2 grid gap-x-6 gap-y-3 md:grid-cols-2">
    {#each Object.entries(FORMATS) as [name, format] (name)}
      {@const text = format()}
      <div class="min-w-0">
        <dt class="flex gap-3 font-semibold">
          {name}
          <button
            type="button"
            class="cursor-pointer font-normal underline underline-offset-2"
            onclick={async () => {
              await navigator.clipboard.writeText(text);
              copied = text;
            }}>{copied === text ? "Copied" : "Copy"}</button
          >
        </dt>
        <dd>
          <pre class="overflow-x-auto border border-(--rule) p-2 font-mono text-xs">{text}</pre>
        </dd>
      </div>
    {/each}
  </dl>
</details>
