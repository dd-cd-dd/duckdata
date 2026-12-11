output "sites" {
  description = "Each site's URL, its Pages project (for `wrangler pages deploy --project-name`) and the project's pages.dev name."
  value = {
    for key, site in { site = module.site, lake = module.lake, console = module.console, chart = module.chart, notebook = module.notebook, docs = module.docs } :
    key => { url = site.url, project_name = site.project_name, subdomain = site.subdomain }
  }
}
