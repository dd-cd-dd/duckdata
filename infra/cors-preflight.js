// The lake's CORS preflight responder: infra/main.tf rewrites every OPTIONS on lake.mallard.fish
// to /cors-preflight and routes that path here. Pages itself answers every OPTIONS with 405, which
// fails any cross-origin read a browser preflights: a suffix range (bytes=-N), If-None-Match, and
// every call from Python `requests` in Firefox, which preflights its script-set User-Agent.
// `*` for the headers because the lake is public and takes no credentials; GET and HEAD only
// because Pages serves nothing else. Firefox keeps the answer for 24 h, Chromium caps it at 2 h.
export default {
  fetch: (request) =>
    request.method === "OPTIONS"
      ? new Response(null, {
          status: 204,
          headers: {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, HEAD",
            "Access-Control-Allow-Headers": "*",
            "Access-Control-Max-Age": "86400",
          },
        })
      : new Response(null, { status: 404 }),
};
