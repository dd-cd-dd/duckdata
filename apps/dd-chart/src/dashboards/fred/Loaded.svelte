<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // A chart's data as it arrives: until the first value, a placeholder of the chart's height; on
  // failure, the error. When `load` is replaced (a new pick), the last value stays, faded, until
  // the new one is in.
  let {
    load,
    what,
    height,
    children,
  }: { load: Promise<T>; what: string; height: string; children: Snippet<[T]> } = $props();

  let shown = $state.raw<{ readonly value: T } | { readonly error: string }>();
  let pending = $state(true);
  $effect(() => {
    const asked = load;
    pending = true;
    asked.then(
      (value) => {
        if (load !== asked) return;
        shown = { value };
        pending = false;
      },
      (error: unknown) => {
        if (load !== asked) return;
        shown = { error: String(error) };
        pending = false;
      },
    );
  });
</script>

{#if shown === undefined}
  <div style:height class="grid place-items-center rounded bg-[#f7f7f7] text-sm text-[#666]">
    Reading {what}…
  </div>
{:else if "error" in shown}
  <p class="text-sm text-red-700">Could not read {what}: {shown.error}</p>
{:else}
  <div class={["space-y-3 transition-opacity", pending && "opacity-50"]}>
    {@render children(shown.value)}
  </div>
{/if}
