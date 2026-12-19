// The hook between the page and HiGHS. solver.ts puts this file's text into the page as a <script>
// when the solver opens, and remove() takes it out again when it closes. It is plain JavaScript that
// runs as it stands: no imports, no build step. What it offers is `Hook` in solver.ts, as
// window.paletteSolver, so while the solver is open the browser's console has it too:
//
//   await paletteSolver.solve({ format: "lp", data: "min 2x + 3y\nst\nx + y >= 1\nend" })

(() => {
  const script = document.currentScript;
  /** Aborted when the hook is removed: ends whatever it still waits for. */
  const closing = new AbortController();
  /** @type {import("./solver").Loader | undefined} */
  let highs;
  /** @type {(phase: import("./solver").Phase) => void} */
  let tell = () => undefined;
  /**
   * The one start all solves wait for; forgotten if it fails, so that the next solve tries again.
   * @type {Promise<import("./solver").Loader> | undefined}
   */
  let started;
  let solving = 0;

  /** @type {(phase: import("./solver").Phase) => void} */
  const report = (phase) => {
    if (!closing.signal.aborted) tell(phase);
  };

  /** @returns {Promise<import("./solver").Loader>} HiGHS, once it is there. */
  function starting() {
    if (highs === undefined) return Promise.reject(new Error("The solver was not started"));
    if (started !== undefined) return started;
    const loader = highs;
    report({ phase: "loading" });
    started = loader.load(closing.signal).then(
      () => {
        report({ phase: "ready" });
        return loader;
      },
      (/** @type {unknown} */ error) => {
        started = undefined;
        report({
          phase: "failed",
          message: error instanceof Error ? error.message : String(error),
        });
        throw error;
      },
    );
    return started;
  }

  window.paletteSolver = {
    start(loader, listener) {
      highs = loader;
      tell = listener;
      // The listener hears of a failure, and so does every solve that waits for this.
      starting().catch(() => undefined);
    },

    async solve(program, options = {}, signal = closing.signal) {
      const until = AbortSignal.any([closing.signal, signal]);
      until.throwIfAborted();
      /** @type {Promise<never>} */
      const cancelled = new Promise((_, reject) => {
        const cancel = () => {
          reject(new DOMException("The solve was cancelled", "AbortError"));
        };
        until.addEventListener("abort", cancel, { once: true });
      });
      const loader = await Promise.race([starting(), cancelled]);
      solving += 1;
      report({ phase: "solving" });
      try {
        return await loader.solve(program, options, until);
      } finally {
        solving -= 1;
        if (solving === 0) report({ phase: "ready" });
      }
    },

    remove() {
      // A second call must not stop the worker of a hook put in since.
      if (closing.signal.aborted) return;
      closing.abort();
      highs?.stop();
      script?.remove();
      delete window.paletteSolver;
    },
  };
})();
//# sourceURL=palette-solver-hook.js
