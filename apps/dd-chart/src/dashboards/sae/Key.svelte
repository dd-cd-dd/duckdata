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
  let peeked = "";
  function set(pin: string, peek: string) {
    [pinned, peeked] = [pin, peek];
    picked = peek === "" ? pin : peek;
  }
</script>

<div class="font-chart flex flex-wrap gap-0.5 text-xs {layout}" role="group" aria-label={label}>
  {#each items as item (item.id)}
    <button
      type="button"
      aria-pressed={pinned === item.id}
      class="inline-flex cursor-pointer items-center gap-1.5 rounded px-1.5 py-0.5 text-left hover:bg-wash aria-pressed:bg-track"
      onclick={() => {
        set(pinned === item.id ? "" : item.id, peeked);
      }}
      onpointerenter={() => {
        set(pinned, item.id);
      }}
      onpointerleave={() => {
        set(pinned, "");
      }}
      onfocus={() => {
        set(pinned, item.id);
      }}
      onblur={() => {
        set(pinned, "");
      }}
    >
      <span
        class="inline-block size-2.5 shrink-0 rounded-full border border-ink"
        style:background-color={item.colour}
      ></span>
      {item.label}
    </button>
  {/each}
</div>
