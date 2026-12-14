// What a tool is in the view: how it runs in the user's browser and how it draws its answer. Each
// src/tools/<slug>/view.ts default-exports implementTool(definition, { run, View }), which closes
// over the tool's own types so that tools of different types sit in one list (src/view/tools.ts).

import type { App } from "@modelcontextprotocol/ext-apps";
import { mount, unmount } from "svelte";
import type { Component } from "svelte";
import { z } from "zod";
import { type Lake, scoped } from "../data/client";
import type { OutcomeKind } from "../answer";
import type { ToolDefinition, ToolInput } from "../tool";

/**
 * Why a call's signal fired, as the signal's reason, in words an answer can give: the host
 * cancelled it, an app tool's time was nearly up, or the view is going.
 */
export class Stopped extends Error {
  override readonly name = "Stopped";
}

/**
 * The Stopped reason when an app tool's time is nearly up, rather than a cancel: a run may then
 * leave its work going in the view (a query landing in a saved file) and answer with where it
 * will be, where a cancel or the view closing means stop.
 */
export class OutOfTime extends Stopped {}

/** What a run is given besides its arguments. */
export interface ToolContext {
  /** The site this build is served from, ending in /: every asset, doc and the lake are under it. */
  readonly site: URL;
  /**
   * The data layer (src/data/): DuckDB with the lake attached, and the view's saved files, in a
   * worker of this page. It starts on the first request, so a tool that never asks never loads it.
   * Every query result it hands out is released when the run ends (`scoped` in client.ts).
   */
  readonly lake: Lake;
  /**
   * Fires when the run must stop, with a Stopped reason: the host cancelled the call, an app
   * tool's 45 s are nearly up (main.ts stops it 5 s short, for DuckDB to let go and the answer to
   * go back), or the view is going. Pass it to every query and save that answers this call; a
   * run that throws once it has fired is answered "<name> was stopped: <reason>.".
   */
  readonly signal: AbortSignal;
  /** How far the run has got, 0 to 100, which the view draws: `Run.progress` takes it as is. */
  readonly progress: (percent: number) => void;
  /**
   * The host the view is connected to, for a tool that talks to it beyond its answer; undefined
   * where the page runs with no host (`vp dev`, the Node tests).
   */
  readonly host: App | undefined;
}

export interface Answer<Shown> {
  /**
   * What the agent reads: the text of an app tool's result, or of the model context a server
   * call's view sends. At most ANSWER_CHARS of it reach the agent.
   */
  readonly text: string;
  /** What the tool's View draws. */
  readonly shown: Shown;
}

/**
 * What a View is given: the arguments, what the run returned for it, and `openLink`, which opens a
 * page through the host where there is one (a new tab where the host refuses or there is none).
 */
export interface ViewProps<Input extends ToolInput, Shown> {
  readonly input: z.output<Input>;
  readonly shown: Shown;
  readonly openLink: (url: string) => void;
}

export interface ToolImplementation<Input extends ToolInput, Shown> {
  readonly run: (input: z.output<Input>, context: ToolContext) => Promise<Answer<Shown>>;
  readonly View: Component<ViewProps<Input, Shown>>;
}

/**
 * How a call went (`OutcomeKind`), in the tool's own words: `told` in src/answer.ts writes what the agent
 * reads of it. `show` draws an answer into the view and returns what removes it.
 */
export type Outcome =
  | {
      readonly kind: "answered";
      readonly text: string;
      readonly show: (target: HTMLElement) => () => void;
    }
  | { readonly kind: Exclude<OutcomeKind, "answered">; readonly text: string };

/** A tool with its types closed over. A class, so discovery can check what a module exported. */
export class ViewTool {
  constructor(
    readonly definition: ToolDefinition,
    /** Checks the agent's arguments, runs, and never throws: a failure is an Outcome too. */
    readonly call: (args: unknown, context: ToolContext) => Promise<Outcome>,
  ) {}
}

export const implementTool = <Input extends ToolInput, Shown>(
  definition: ToolDefinition<Input>,
  { run, View }: ToolImplementation<Input, Shown>,
): ViewTool =>
  new ViewTool(definition, async (args, context) => {
    const parsed = definition.input.safeParse(args);
    if (!parsed.success) return { kind: "refused", text: z.prettifyError(parsed.error) };
    const input = parsed.data;
    const scope = scoped(context.lake);
    try {
      const { text, shown } = await run(input, { ...context, lake: scope.lake });
      const { host } = context;
      // The host may refuse a link (openLink's isError) or fail to answer; a new tab is then tried.
      const openLink = (url: string): void => {
        const fallback = (): void => void window.open(url, "_blank", "noopener");
        if (host) {
          host.openLink({ url }).then(({ isError }) => {
            if (isError === true) fallback();
          }, fallback);
        } else fallback();
      };
      return {
        kind: "answered",
        text,
        show: (target) => {
          const drawn = mount(View, { target, props: { input, shown, openLink } });
          return () => void unmount(drawn);
        },
      };
    } catch (error) {
      const reason: unknown = context.signal.reason;
      if (context.signal.aborted && reason instanceof Stopped) {
        return { kind: "stopped", text: reason.message };
      }
      return { kind: "failed", text: error instanceof Error ? error.message : String(error) };
    } finally {
      scope.end();
    }
  });
