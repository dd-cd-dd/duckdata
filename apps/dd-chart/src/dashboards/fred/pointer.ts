/**
 * Handlers that read a chart out where the pointer is, in px from the element's top left. A tap reads
 * too, and what it shows stays until the element loses focus, so it needs a tabindex: `click` rather
 * than `pointerdown`, as it comes after the blur of the chart tapped before.
 */
export function pointing(
  point: (x: number, y: number, target: EventTarget | null) => void,
  leave: () => void,
) {
  const read = (e: MouseEvent): void => {
    if (!(e.currentTarget instanceof Element)) return;
    const box = e.currentTarget.getBoundingClientRect();
    point(e.clientX - box.left, e.clientY - box.top, e.target);
  };
  return {
    onclick: read,
    onpointermove: read,
    onpointerleave: (e: PointerEvent): void => {
      if (e.pointerType !== "touch") leave();
    },
    onpointercancel: leave,
    onblur: leave,
  };
}
