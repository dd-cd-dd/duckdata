// execute's code worker: tools/execute.ts starts a fresh one from a blob: for each call (Vite's
// ?worker&inline, a classic script, as engine.worker.ts is started) and terminates it when the
// call ends or is stopped, which is what stops an endless loop. sandbox.ts's `serve` is all it
// does, over this worker's own global.

import { serve } from "./sandbox";

serve({
  addEventListener: (type, listener) => {
    addEventListener(type, listener);
  },
  postMessage: (message) => {
    postMessage(message);
  },
});
