import type { Attachment } from "svelte/attachments";
import { on } from "svelte/events";

/** On a chart's box: a press anywhere else clears the pick, as leaving does for a mouse. */
export const dismiss =
  (clear: () => void): Attachment =>
  (box) =>
    on(document, "pointerdown", ({ target }) => {
      if (!(target instanceof Node && box.contains(target))) clear();
    });
