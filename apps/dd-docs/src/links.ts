import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { defineMdastPlugin } from "satteri";
import { docsPath, routeOf, urlOf } from "./routes.ts";

const external = /^(?:[a-z][a-z0-9+.-]*:|\/\/)/i;

/**
 * Makes the relative links between docs work on the site. A link to a markdown file (or to a
 * directory with a README.md) in docs/ becomes that page's URL, keeping its #anchor; one to a .ttl
 * file there becomes that file's; links with a scheme and bare #anchors are left alone. Any other
 * link, which points outside docs/ (at repo source) or at nothing, is replaced by its text: the
 * site has no such page, so a link would only 404. Those inside docs/ are warned about, as they are
 * broken in the source too.
 */
export const docLinks = defineMdastPlugin({
  name: "dd-docs:links",
  link(node, ctx) {
    if (ctx.fileURL === undefined || external.test(node.url) || node.url.startsWith("#")) return;
    const [target = "", anchor] = node.url.split("#", 2);
    const absolute = path.resolve(path.dirname(fileURLToPath(ctx.fileURL)), decodeURI(target));
    const relative = path.relative(docsPath, absolute);
    if (relative.startsWith("..")) {
      ctx.replaceNode(node, node.children);
      return;
    }
    if (relative.endsWith(".ttl") && existsSync(absolute)) {
      ctx.setField(node, "url", `/${relative}`);
      return;
    }
    const source = absolute.endsWith(".md") ? relative : path.join(relative, "README.md");
    if (!existsSync(path.join(docsPath, source))) {
      console.warn(
        `dd-docs: ${path.relative(docsPath, fileURLToPath(ctx.fileURL))}: ${node.url} is not a doc`,
      );
      ctx.replaceNode(node, node.children);
      return;
    }
    ctx.setField(node, "url", urlOf(routeOf(source)) + (anchor === undefined ? "" : `#${anchor}`));
  },
});
