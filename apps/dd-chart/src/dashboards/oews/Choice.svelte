<script lang="ts" generics="T extends string | number">
  // Visible native radio buttons: one tab stop per group, arrow keys move and select.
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
  <legend class="float-left mr-1 text-[#666]">{label}</legend>
  {#each options as option (option.value)}
    <label class="inline-flex cursor-pointer items-center gap-1.5">
      <input type="radio" class="accent-[#191919]" {name} value={option.value} bind:group={value} />
      {option.label}
    </label>
  {/each}
</fieldset>
