<script lang="ts" generics="T extends string">
  // Visible native radio buttons: one tab stop per group, arrow keys move and select. Drawn here
  // (a ring, with a dot when chosen) in the figure's ink, as the browser's own unchecked button is
  // a filled dark disc on a dark figure and reads as chosen.
  let {
    label,
    options,
    value = $bindable(),
  }: {
    label: string;
    options: readonly { readonly value: T; readonly label: string }[];
    value: T;
  } = $props();

  const name = $props.id();
</script>

<fieldset class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
  <legend class="float-left mr-1 text-secondary">{label}</legend>
  {#each options as option (option.value)}
    <label class="inline-flex cursor-pointer items-center gap-1.5">
      <input
        type="radio"
        class="size-3.5 shrink-0 cursor-pointer appearance-none rounded-full border-[1.5px] border-ink bg-transparent checked:bg-ink checked:shadow-[inset_0_0_0_2.5px_var(--surface)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
        {name}
        value={option.value}
        bind:group={value}
      />
      {option.label}
    </label>
  {/each}
</fieldset>
