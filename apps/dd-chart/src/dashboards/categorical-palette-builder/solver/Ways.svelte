<script lang="ts">
  import { NAMES, type Change, type WayOut } from "./model";

  // Restrictions and how far each would have to be loosened for the colour beside it.
  let {
    ways,
    note,
    disabled = false,
    onloosen,
  }: {
    ways: readonly WayOut[];
    /** What to say below the changes. */
    note?: (way: WayOut) => string;
    disabled?: boolean;
    onloosen: (way: WayOut) => void;
  } = $props();

  const range = ([from, to]: readonly [number, number]) => `${String(from)}–${String(to)}`;
  const described = (change: Change): string => {
    const name = NAMES[change.restriction];
    if (change.restriction === "h" || change.restriction === "c" || change.restriction === "l")
      return `${name}: ${range(change.from)} to ${range(change.to)}`;
    const unit = change.restriction === "hueWithin" ? "°" : " ΔE";
    return `${name}: ${String(change.from)} to ${String(change.to)}${unit}`;
  };
</script>

<ul class={["space-y-2", disabled && "opacity-50"]}>
  {#each ways as way (way)}
    <li class="flex items-center gap-2">
      <span class="h-8 w-8 shrink-0" style:background={way.colour.hex}></span>
      <span class="min-w-0 flex-1">
        {#each way.changes as change (change.restriction)}
          <span class="block">{described(change)}</span>
        {/each}
        {#if note}<span class="block text-xs">{note(way)}</span>{/if}
      </span>
      <button
        type="button"
        class="cursor-pointer underline underline-offset-2 disabled:cursor-default"
        aria-label="Loosen {way.changes.map(described).join(', ')}"
        {disabled}
        onclick={() => {
          onloosen(way);
        }}>Loosen</button
      >
    </li>
  {/each}
</ul>
