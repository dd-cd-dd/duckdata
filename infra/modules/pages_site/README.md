# pages_site

One static site: a direct-upload Cloudflare Pages project, the proxied CNAME that points a hostname
at it, and that hostname attached to the project as its custom domain.

## Variables

All four are required: none has a default, and none accepts `null`.

| Name | Type | Default | Purpose |
| --- | --- | --- | --- |
| `account_id` | `string` | none | The Cloudflare account that owns the Pages project. |
| `zone_id` | `string` | none | The Cloudflare zone that holds `hostname`. The CNAME is created in it. |
| `project_name` | `string` | none | The Pages project's name, unique in the account. It is what `wrangler pages deploy --project-name` takes. |
| `hostname` | `string` | none | The name the site is served at: the zone's apex or a name under it. It is the CNAME's name and the project's custom domain. Must be a bare lowercase DNS name, with no scheme and no trailing dot. |

`hostname` is the only validated variable. The root also builds zone rule expressions and a Workers
route from it, and a malformed name there would be accepted but never match a request.
