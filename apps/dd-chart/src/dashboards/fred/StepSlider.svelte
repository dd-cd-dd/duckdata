<script lang="ts">
  // The keyboard's way to pick one of `count` marks: a native range input, hidden, so the box around
  // it draws the focus outline. Focus starts at the last mark; Escape and leaving clear the pick.
  let {
    active,
    count,
    label,
    text,
    pick,
  }: {
    /** The mark picked, also by the pointer; −1 for none. */
    active: number;
    count: number;
    label: string;
    /** What a screen reader hears at the mark. */
    text: string;
    pick: (i: number) => void;
  } = $props();

  const value = $derived(active < 0 ? count - 1 : active);
</script>

<input
  class="sr-only"
  type="range"
  min="0"
  max={count - 1}
  {value}
  aria-label={label}
  aria-valuetext={text}
  oninput={(e) => {
    pick(e.currentTarget.valueAsNumber);
  }}
  onkeydown={(e) => {
    if (e.key === "Escape") pick(-1);
    // A key that cannot move off the end fires no input, so after Escape it has to bring the pick back.
    else if (/^(Arrow|Page|Home|End)/.test(e.key)) pick(value);
  }}
  onfocus={() => {
    pick(value);
  }}
  onblur={() => {
    pick(-1);
  }}
/>
