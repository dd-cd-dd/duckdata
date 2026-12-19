<script lang="ts">
  import { formatShare } from "../format";
  import Frame from "../Frame.svelte";
  import Loaded from "../Loaded.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import {
    BANDS,
    formatDollars,
    indexOf,
    loadHoldings,
    type Holdings,
    type Measure,
    type Quarter,
  } from "./load";

  const load = loadHoldings();
  let measure = $state<Measure>("share");
  const MEASURES: readonly { readonly value: Measure; readonly label: string }[] = [
    { value: "share", label: "Share of the total" },
    { value: "dollars", label: "Dollars" },
  ];

  const share = (q: Quarter | undefined, key: (typeof BANDS)[number]["key"]): number =>
    q === undefined ? 0 : (q.bands[indexOf(key)] ?? 0) / q.total;
  const peak = (h: Holdings, pick: (q: Quarter) => number): Quarter | undefined =>
    h.quarters.reduce<Quarter | undefined>(
      (best, q) => (best && pick(best) >= pick(q) ? best : q),
      undefined,
    );
  const year = (q: Quarter | undefined): string => q?.label.slice(-4) ?? "";

  function takeaway(h: Holdings): string {
    const now = h.quarters.at(-1);
    const banks = peak(h, (q) => share(q, "banks"));
    if (measure === "share")
      return `Banks and thrifts held ${formatShare(share(banks, "banks"), 1)} of home mortgages in ${year(banks)}; Fannie, Freddie and the agency pools passed them in ${year(h.crossover)} and now hold ${formatShare(share(now, "gses"), 1)} of the ${formatDollars(now?.total ?? 0)}, against the banks' ${formatShare(share(now, "banks"), 1)}.`;
    const fall = h.slumps[0];
    const today = `${formatDollars(now?.total ?? 0)} today`;
    if (fall === undefined)
      return `The total has never fallen since ${year(h.quarters[0])}: ${today}.`;
    const { peak: top, trough, regained } = fall;
    const back = regained
      ? `only passed that peak again in ${regained.label}`
      : "is still below that peak";
    const lead =
      h.slumps.length === 1
        ? `The total never once fell from ${year(h.quarters[0])} to ${top.label} (${formatDollars(top.total)})`
        : `The total's deepest fall came after ${top.label} (${formatDollars(top.total)})`;
    return `${lead}; it shrank to ${formatDollars(trough.total)} by ${trough.label} and ${back} (${today}).`;
  }

  function caption(h: Holdings): string {
    const now = h.quarters.at(-1);
    const pls = peak(h, (q) => share(q, "private"));
    if (measure === "share") {
      const first = h.quarters[0];
      const insurers = peak(h, (q) => share(q, "insurers"));
      return `The purple wedge is private-label securitisation: ${formatShare(share(pls, "private"), 1)} of the total in ${year(pls)}, ${formatShare(share(now, "private"), 1)} now. At the far left, households (mostly sellers lending to their buyers) held ${formatShare(share(first, "households"), 1)} in ${year(first)} and life insurers ${formatShare(share(insurers, "insurers"), 1)} in ${year(insurers)}; together they hold ${formatShare(share(now, "households") + share(now, "insurers"), 1)} today.`;
    }
    const fall = h.slumps[0];
    if (fall === undefined) return "";
    const change = (key: (typeof BANDS)[number]["key"]): string => {
      const d = (fall.trough.bands[indexOf(key)] ?? 0) - (fall.peak.bands[indexOf(key)] ?? 0);
      return `${d < 0 ? "lost" : "gained"} ${formatDollars(Math.abs(d))}`;
    };
    return `From ${fall.peak.label} to ${fall.trough.label} private-label securities ${change("private")} and banks ${change("banks")}, while Fannie, Freddie and the agency pools ${change("gses")}.`;
  }
</script>

<Frame
  title="Who holds America's home mortgages, 1945 to today"
  deck="All one-to-four-family mortgage debt at each quarter's end, split by who holds it, from the Federal Reserve's Financial Accounts (Z.1). Hover or use the arrow keys for every holder in any quarter."
>
  <RadioGroup label="Show" options={MEASURES} bind:value={measure} />
  <Loaded {load} what="twelve holders' mortgages, 1945 to today" height="460px">
    {#snippet children(holdings: Holdings)}
      {@const rows = holdings.quarters.filter(
        (q, i) => q.label.startsWith("Q4") || i === holdings.quarters.length - 1,
      )}
      {@const note = caption(holdings)}
      <p class="text-sm">{takeaway(holdings)}</p>
      <ul
        class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-xs"
        aria-label="Holders, top of the stack first"
      >
        {#each BANDS.toReversed() as band (band.key)}
          <li class="inline-flex items-center gap-1.5" title={band.gloss}>
            <span class="inline-block size-2.5 rounded-[2px]" style:background-color={band.fill}
            ></span>
            {band.label}
          </li>
        {/each}
      </ul>
      <Chart {holdings} {measure} />
      {#if note !== ""}
        <p class="text-sm text-secondary">{note}</p>
      {/if}
      <p class="text-xs text-secondary">
        Twelve Z.1 sectors that sum exactly to the All Sectors total every quarter; "Others" folds
        seven that never held more than about 5%. Year-ends only before 1952. GSEs and pools are
        taken together, so the 2010 move of pools onto Fannie's and Freddie's balance sheets draws
        no cliff.
      </p>
      <TableView summary="{rows.length} quarter-ends">
        <thead>
          <tr>
            <th>Quarter</th>
            <th>Total</th>
            {#each BANDS as band (band.key)}
              <th class="align-bottom whitespace-normal" title={band.gloss}>{band.label}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each rows as q (q.label)}
            <tr>
              <td class="whitespace-nowrap">{q.label}</td>
              <td>{formatDollars(q.total)}</td>
              {#each q.bands as value, b (b)}
                <td>
                  {measure === "share" ? formatShare(value, q.total) : formatDollars(value)}
                </td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/snippet}
  </Loaded>
</Frame>
