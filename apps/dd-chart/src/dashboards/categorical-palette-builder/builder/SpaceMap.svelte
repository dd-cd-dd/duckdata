<script lang="ts">
  import chroma from "chroma-js";
  import type { Hex } from "../../palette/colour";
  import { palette } from "../../palette/palette.svelte";
  import { samplesIn, type Space } from "../../palette/space";

  // The colours the space allows, laid out as iwanthue lays them out before it clusters them, with
  // the palette's own marked. Pointing at a swatch leaves only the colours nearest to it.
  let { space, focused }: { space: Space; focused: Hex | undefined } = $props();

  const HEIGHT = 260;
  const PAD = 10;
  let width = $state(0);
  let canvas = $state<HTMLCanvasElement>();

  type Lab = readonly [l: number, a: number, b: number];
  const project = ([l, a, b]: Lab): readonly [x: number, y: number] => [
    -(a - 0.25 * l - 0.3 * b),
    0.8 * (b - 1.1 * l + 0.1 * a),
  ];
  // The whole space, whatever part of it is allowed, so colours stay where they are as it narrows.
  const everything = samplesIn({ h: [0, 360], c: [0, 200], l: [0, 100] }).map((s) =>
    project(s.lab),
  );
  const xs = everything.map(([x]) => x);
  const ys = everything.map(([, y]) => y);
  const bounds = {
    left: Math.min(...xs),
    right: Math.max(...xs),
    top: Math.min(...ys),
    bottom: Math.max(...ys),
  };

  const samples = $derived(samplesIn(space));
  const marks = $derived(palette.colors.map((hex) => ({ hex, lab: chroma(hex).lab() })));
  const distance = (a: Lab, b: Lab) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

  $effect(() => {
    const context = canvas?.getContext("2d");
    if (!canvas || !context || width === 0) return;
    const ratio = devicePixelRatio;
    canvas.width = width * ratio;
    canvas.height = HEIGHT * ratio;
    context.scale(ratio, ratio);
    const scale = Math.min(
      (width - 2 * PAD) / (bounds.right - bounds.left),
      (HEIGHT - 2 * PAD) / (bounds.bottom - bounds.top),
    );
    const place = (lab: Lab): readonly [x: number, y: number] => {
      const [x, y] = project(lab);
      return [
        width / 2 + (x - (bounds.left + bounds.right) / 2) * scale,
        HEIGHT / 2 + (y - (bounds.top + bounds.bottom) / 2) * scale,
      ];
    };
    const dot = (lab: Lab, radius: number) => {
      context.beginPath();
      context.arc(...place(lab), radius, 0, 2 * Math.PI);
    };
    for (const sample of samples) {
      const nearest = marks.reduce((a, b) =>
        distance(b.lab, sample.lab) < distance(a.lab, sample.lab) ? b : a,
      );
      context.globalAlpha = focused === undefined || nearest.hex === focused ? 1 : 0.08;
      context.fillStyle = sample.hex;
      dot(sample.lab, 4);
      context.fill();
    }
    context.globalAlpha = 1;
    context.lineWidth = 2;
    context.strokeStyle = palette.ink;
    for (const mark of marks) {
      context.fillStyle = mark.hex;
      dot(mark.lab, 7);
      context.fill();
      context.stroke();
    }
  });
</script>

<figure class="chart-ground min-w-0 space-y-1">
  <div bind:clientWidth={width} style:height="{HEIGHT}px">
    <canvas bind:this={canvas} class="block" style:width="{width}px" style:height="{HEIGHT}px"
    ></canvas>
  </div>
  <figcaption class="text-xs">
    Colours the space allows, the palette's outlined. Point at a swatch to see the ones nearest it.
  </figcaption>
</figure>
