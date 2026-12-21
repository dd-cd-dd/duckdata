// The view's page, which infra/cf.tf uploads beside mcp-sidebar.js as a text module.
declare module "*.html" {
  const html: string;
  export default html;
}
