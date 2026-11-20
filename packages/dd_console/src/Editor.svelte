<script lang="ts">
  // A CodeMirror 6 SQL editor. It is editable in every engine state; completion starts plain and
  // switches to the lake's schemas, tables, columns and DuckDB's keywords once the engine is ready.

  import { basicSetup, EditorView } from "codemirror";
  import { PostgreSQL, sql, SQLDialect } from "@codemirror/lang-sql";
  import { Compartment, type Extension, Prec } from "@codemirror/state";
  import { keymap } from "@codemirror/view";
  import { untrack } from "svelte";
  import type { Attachment } from "svelte/attachments";
  import { catalogNamespace, type Completion, type EditorApi } from "./editor";

  interface Props {
    completion: Completion;
    /** Ctrl/Cmd+Enter. */
    onRun: () => void;
    /** The whole text, once at creation and after every change. */
    onChange: (text: string) => void;
    onReady: (api: EditorApi) => void;
  }
  const { completion, onRun, onChange, onReady }: Props = $props();

  const STORAGE_KEY = "lake-console:sql";
  const DEFAULT_SQL = "select * from lake.raw.bls.oews.series limit 100";

  function language(c: Completion): Extension {
    return c.kind === "none"
      ? sql({ upperCaseKeywords: false })
      : sql({
          dialect: SQLDialect.define({ ...PostgreSQL.spec, keywords: c.keywords.join(" ") }),
          schema: { lake: catalogNamespace(c.nodes) },
          upperCaseKeywords: false,
        });
  }

  function storedText(): string {
    try {
      return localStorage.getItem(STORAGE_KEY) ?? DEFAULT_SQL;
    } catch {
      return DEFAULT_SQL;
    }
  }

  const languageSlot = new Compartment();
  let live = $state.raw<{ kind: "none" } | { kind: "live"; view: EditorView }>({ kind: "none" });

  const mount: Attachment<HTMLDivElement> = (parent) => {
    const view = new EditorView({
      parent,
      doc: storedText(),
      extensions: [
        Prec.highest(
          keymap.of([
            {
              key: "Mod-Enter",
              run: () => {
                onRun();
                return true;
              },
            },
          ]),
        ),
        basicSetup,
        languageSlot.of(untrack(() => language(completion))),
        EditorView.updateListener.of((update) => {
          if (update.docChanged) {
            const text = update.state.doc.toString();
            try {
              localStorage.setItem(STORAGE_KEY, text);
            } catch {
              // Storage is unavailable or full; the text just is not remembered.
            }
            onChange(text);
          }
        }),
        EditorView.contentAttributes.of({ "aria-label": "SQL editor" }),
      ],
    });
    live = { kind: "live", view };
    onChange(view.state.doc.toString());
    onReady({
      // A name inserted right after a word, a quote or a closing bracket gets a space before it,
      // and one right before a word or a quote gets a space after it, so it never joins a
      // neighbouring token (`where i > 10lake.raw`).
      insert: (text) => {
        const { from, to } = view.state.selection.main;
        const before = /[\w"'`)\]]/.test(view.state.sliceDoc(Math.max(0, from - 1), from))
          ? " "
          : "";
        const after = /[\w"'`]/.test(view.state.sliceDoc(to, to + 1)) ? " " : "";
        view.dispatch(view.state.replaceSelection(`${before}${text}${after}`));
        view.focus();
      },
    });
    return () => {
      live = { kind: "none" };
      view.destroy();
    };
  };

  $effect(() => {
    const extension = language(completion);
    if (live.kind === "live") {
      live.view.dispatch({ effects: languageSlot.reconfigure(extension) });
    }
  });
</script>

<div class="editor" {@attach mount}></div>

<style>
  /* Never squeezed by a short window: the work area scrolls instead, and the resize handle wins. */
  .editor {
    flex: none;
    height: 12rem;
    resize: vertical;
    overflow: hidden;
    border: 1px solid #999;
  }
  .editor :global(.cm-editor) {
    height: 100%;
  }
  .editor :global(.cm-editor.cm-focused) {
    outline: 2px solid #3b6fd8;
  }
  .editor :global(.cm-scroller) {
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 13px;
  }
</style>
