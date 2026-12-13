// A GET (or any method) of https://us-proxy.mallard.fish/<TOKEN>/<host>/<path>?<query> is fetched
// as https://<host>/<path>?<query> with the same method, headers and body, and the answer streams
// back untouched. infra/main.tf places this in the US, for sources that refuse networks elsewhere.
// Any other path is a 404: TOKEN keeps this from being an open proxy.
export default {
  fetch(request: Request, env: { TOKEN: string }): Response | Promise<Response> {
    const url = new URL(request.url);
    const prefix = `/${env.TOKEN}/`;
    return url.pathname.startsWith(prefix)
      ? fetch(new Request(`https://${url.pathname.slice(prefix.length)}${url.search}`, request))
      : new Response(null, { status: 404 });
  },
};
