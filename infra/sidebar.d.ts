// The views' pages, which infra/cf.tf uploads beside mcp-sidebar.js as text modules.
declare module "*.html" {
  const html: string;
  export default html;
}
