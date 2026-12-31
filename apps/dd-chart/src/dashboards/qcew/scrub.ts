import type { ScaleLinear } from "d3-scale";
import type { SVGAttributes } from "svelte/elements";

/**
 * Makes a time chart's svg a slider over the whole numbers `first` to `last` on `x`: the pointer, a
 * tap or the keys pick one, and leaving clears it. A tap keeps its pick once the finger lifts.
 */
export function scrub(
  x: ScaleLinear<number, number>,
  [first, last]: readonly [first: number, last: number],
  at: number | undefined,
  pick: (at: number | undefined) => void,
  page = 10,
): SVGAttributes<SVGSVGElement> {
  const now = at ?? last;
  const go = (to: number) => {
    pick(Math.max(first, Math.min(last, Math.round(to))));
  };
  const point = (e: PointerEvent & { readonly currentTarget: SVGSVGElement }) => {
    go(x.invert(e.clientX - e.currentTarget.getBoundingClientRect().left));
  };
  const clear = () => {
    pick(undefined);
  };
  return {
    role: "slider",
    tabindex: 0,
    "aria-valuemin": first,
    "aria-valuemax": last,
    "aria-valuenow": now,
    onpointerdown: point,
    onpointermove: point,
    onpointercancel: clear,
    onpointerleave: (e) => {
      if (e.pointerType !== "touch") clear();
    },
    onfocus: () => {
      go(now);
    },
    onblur: clear,
    onkeydown: (e) => {
      const steps: Readonly<Record<string, number>> = {
        ArrowLeft: now - 1,
        ArrowRight: now + 1,
        PageUp: now - page,
        PageDown: now + page,
        Home: first,
        End: last,
      };
      const to = steps[e.key];
      if (to === undefined) return;
      e.preventDefault();
      go(to);
    },
  };
}
