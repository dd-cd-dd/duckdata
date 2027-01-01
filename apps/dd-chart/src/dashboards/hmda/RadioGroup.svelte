<script lang="ts" generics="T extends string">
  // Visible native radio buttons: one tab stop per group, arrow keys move and select.
  let {
    label,
    options,
    value = $bindable(),
  }: {
    label: string;
    /** `off`: why the option cannot be chosen now, on hover. */
    options: readonly { readonly value: T; readonly label: string; readonly off?: string }[];
    value: T;
  } = $props();
  const name = $props.id();
</script>

<fieldset class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
  <legend class="float-left mr-1 text-secondary">{label}</legend>
  {#each options as { value: key, label: text, off = "" } (key)}
    <label
      class="inline-flex items-center gap-1.5 {off === ''
        ? 'cursor-pointer'
        : 'cursor-not-allowed text-secondary'}"
      title={off}
    >
      <input
        type="radio"
        class="accent-ink"
        {name}
        value={key}
        bind:group={value}
        disabled={off !== ""}
      />
      {text}
    </label>
  {/each}
</fieldset>
