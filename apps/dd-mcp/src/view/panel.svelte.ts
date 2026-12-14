// What the view shows: every call it has run, oldest first, each running or answered, and a note
// while it has none. A call stays drawn until the view closes, so a chart is not lost when another
// app tool is called here, and every View is released by the same teardown.

import type { Outcome } from "./tool";

export interface Call {
  readonly id: number;
  readonly name: string;
  readonly title: string;
  readonly args: unknown;
  readonly state:
    | {
        readonly kind: "running";
        /** The run's own estimate of how far it has got, once it has given one. */
        readonly percent: number | undefined;
      }
    | { readonly kind: "done"; readonly outcome: Outcome };
}

export const panel = $state<{ note: string; calls: Call[] }>({
  note: "Connecting to the host.",
  calls: [],
});

let ids = 0;

/** Add a running call, and return what updates it. */
export function begin(name: string, title: string, args: unknown): (state: Call["state"]) => void {
  const id = ++ids;
  panel.calls.push({ id, name, title, args, state: { kind: "running", percent: undefined } });
  return (state) => {
    panel.calls = panel.calls.map((call) => (call.id === id ? { ...call, state } : call));
  };
}
