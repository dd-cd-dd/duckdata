<script lang="ts" generics="T">
  import type { Snippet } from "svelte";
  import type { Hex } from "../../palette/colour";

  // One chart's frame: title, what is drawn, a key, then the chart once its data is here. The
  // chart's height is held while it loads.
  let {
    title,
    note,
    key = [],
    load,
    height,
    children,
  }: {
    title: string;
    note: string;
    key?: readonly { readonly name: string; readonly colour: Hex }[];
    load: Promise<T>;
    height: number;
    children: Snippet<[T]>;
  } = $props();
</script>

<figure class="min-w-0 space-y-3">
  <figcaption>
    <h3 class="text-sm font-semibold">{title}</h3>
    <p class="text-xs">{note}</p>
  </figcaption>
  {#if key.length > 0}
    <ul class="flex flex-wrap gap-x-4 gap-y-1 text-xs">
      {#each key as { name, colour } (name)}
        <li class="flex items-center gap-1.5">
          <span class="size-3 rounded-xs" style:background-color={colour}></span>{name}
        </li>
      {/each}
    </ul>
  {/if}
  {#await load}
    <p class="grid place-items-center rounded bg-wash text-sm" style:height="{height}px">
      Loading…
    </p>
  {:then data}
    {@render children(data)}
  {:catch error}
    <p class="on-white rounded px-2 py-1 text-sm text-red-700">
      Could not read the data: {String(error)}
    </p>
  {/await}
</figure>
