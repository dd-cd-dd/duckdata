import type { APIRoute, GetStaticPaths, InferGetStaticPropsType } from "astro";

const prefix = "../../../../docs/";
/** The RDF mappings under docs/, which Vite reads as text when it bundles this page. */
const mappings = import.meta.glob<string>("../../../../docs/**/*.ttl", {
  query: "?raw",
  import: "default",
  eager: true,
});

/** Each is served as it is, at its path under docs/, for a reader to download. */
export const getStaticPaths = (() =>
  Object.entries(mappings).map(([file, body]) => ({
    params: { path: file.slice(prefix.length).replace(/\.ttl$/, "") },
    props: { body },
  }))) satisfies GetStaticPaths;

export const GET: APIRoute<InferGetStaticPropsType<typeof getStaticPaths>> = ({ props }) =>
  new Response(props.body, { headers: { "content-type": "text/turtle" } });
