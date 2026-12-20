import type { Answer, Question, Reply } from "./solve";

/** How long a change waits for the next one, so that a slider being dragged asks once. */
const DRAG_MS = 80;

export interface Tuner {
  /**
   * Asks for a palette; `told` gets every answer to it, the last one complete, or "failed". A later
   * question takes the place of this one, which is not heard of again.
   */
  readonly ask: (question: Question, told: (answer: Answer | "failed") => void) => void;
  readonly close: () => void;
}

/** A worker that tunes one palette at a time. One still busy with an outdated question is ended. */
export function openTuner(): Tuner {
  let worker: Worker | undefined;
  let busy = false;
  let waiting: ReturnType<typeof setTimeout> | undefined;
  const stop = (): void => {
    clearTimeout(waiting);
    if (!busy || worker === undefined) return;
    // What it has already sent may still arrive.
    worker.onmessage = worker.onerror = null;
    worker.terminate();
    worker = undefined;
    busy = false;
  };
  return {
    ask(question, told) {
      stop();
      waiting = setTimeout(() => {
        worker ??= new Worker(new URL("./tuner.worker.ts", import.meta.url), { type: "module" });
        busy = true;
        worker.onmessage = ({ data }: MessageEvent<Reply>) => {
          if (data === "done") busy = false;
          else told(data);
        };
        worker.onerror = () => {
          stop();
          told("failed");
        };
        worker.postMessage(question);
      }, DRAG_MS);
    },
    close() {
      stop();
      worker?.terminate();
      worker = undefined;
    },
  };
}
