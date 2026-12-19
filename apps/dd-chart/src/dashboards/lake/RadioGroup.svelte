<script lang="ts" generics="T extends string">
  // Visible native radio buttons: one tab stop per group, arrow keys move and select. Options the
  // current focus rules out are disabled, not hidden.
  let {
    label,
    options,
    value = $bindable(),
    disabled = [],
    hints = {},
  }: {
    label: string;
    options: readonly { readonly value: T; readonly label: string }[];
    value: T;
    disabled?: readonly T[];
    hints?: Partial<Record<T, string>>;
  } = $props();

  const name = $props.id();
</script>

<fieldset class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
  <legend class="float-left mr-1 text-secondary">{label}</legend>
  {#each options as option (option.value)}
    {@const off = disabled.includes(option.value)}
    <label
      class={[
        "inline-flex items-center gap-1.5",
        off ? "cursor-default text-secondary/60" : "cursor-pointer",
      ]}
      title={hints[option.value]}
    >
      <input
        type="radio"
        class="accent-ink"
        {name}
        value={option.value}
        bind:group={value}
        disabled={off}
      />
      {option.label}
    </label>
  {/each}
</fieldset>
