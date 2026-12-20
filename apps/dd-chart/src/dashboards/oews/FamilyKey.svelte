<script lang="ts">
  import { FAMILIES } from "./data";

  // The key of the four occupation families: the same colours in every chart whose marks are
  // occupations or major groups.
</script>

<ul class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-[13px]">
  {#each FAMILIES as f (f.label)}
    <li class="inline-flex items-center gap-1.5">
      <span
        class="inline-block size-2.5 rounded-sm border border-ink"
        style:background-color={f.color}
      ></span>
      {f.label}
    </li>
  {/each}
</ul>
