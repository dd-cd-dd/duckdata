<script lang="ts">
  // A colour key whose entries pick out their marks: hovering or focusing one previews it, a click
  // pins it, and `picked` is the previewed entry, else the pinned one, else "".
  let {
    items,
    picked = $bindable(""),
    label,
    class: layout = "",
  }: {
    items: readonly { readonly id: string; readonly label: string; readonly colour: string }[];
    picked?: string;
    label: string;
    class?: string;
  } = $props();

  let pinned = $state("");
  const unpeek = () => (picked = pinned);
</script>

<div class="font-chart flex flex-wrap gap-0.5 text-xs {layout}" role="group" aria-label={label}>
  {#each items as { id, label, colour } (id)}
    {@const peek = () => (picked = id)}
    <button
      type="button"
      aria-pressed={pinned === id}
      class="inline-flex cursor-pointer items-center gap-1.5 rounded px-1.5 py-0.5 text-left hover:bg-wash aria-pressed:bg-track"
      onclick={() => (picked = pinned = pinned === id ? "" : id)}
      onpointerenter={peek}
      onpointerleave={unpeek}
      onfocus={peek}
      onblur={unpeek}
    >
      <span class="inline-block size-2.5 shrink-0 rounded-full" style:background-color={colour}
      ></span>
      {label}
    </button>
  {/each}
</div>
