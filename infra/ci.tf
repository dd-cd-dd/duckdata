# The deployment CI (.github/workflows/pages.yml): a pushed tag pages-<site> deploys that site.
# Three things keep its Cloudflare token to that use. Only the repository's admin may create, move
# or delete a pages-* tag; the token is a secret of the `pages` environment, not of the
# repository; and that environment admits only runs on a pages-* tag.

locals {
  github_repository = "duckdata"
}

# An account-owned token that may write the account's Pages projects, which Cloudflare cannot
# narrow to single projects, and read the objects of the tfstate bucket, where the workflow finds
# the sites. Permission groups are named by id, their stable key:
# GET /accounts/{account_id}/tokens/permission_groups lists them.
resource "cloudflare_account_token" "ci" {
  account_id = local.account_id
  name       = "duckdata-ci"
  policies = [{
    effect            = "allow"
    permission_groups = [{ id = "8d28297797f24fb8a0c332fe0866ec89" }] # Pages Write
    resources         = jsonencode({ "com.cloudflare.api.account.${local.account_id}" = "*" })
    }, {
    effect            = "allow"
    permission_groups = [{ id = "6a018a9f2fc74eb6b293b0c548f38b39" }] # Workers R2 Storage Bucket Item Read
    resources         = jsonencode({ "com.cloudflare.edge.r2.bucket.${local.account_id}_default_tfstate" = "*" })
  }]
}

# Every rule binds whoever is not a bypass actor, and role 5 is the repository's admin: moving a
# tag to deploy again is that admin's `git push -f`.
resource "github_repository_ruleset" "pages_tags" {
  repository  = local.github_repository
  name        = "pages deploy tags"
  target      = "tag"
  enforcement = "active"

  bypass_actors {
    actor_id    = 5
    actor_type  = "RepositoryRole"
    bypass_mode = "always"
  }

  conditions {
    ref_name {
      include = ["refs/tags/pages-*"]
      exclude = []
    }
  }

  rules {
    creation         = true
    update           = true
    deletion         = true
    non_fast_forward = true
  }
}

resource "github_repository_environment" "pages" {
  repository  = local.github_repository
  environment = "pages"

  deployment_branch_policy {
    protected_branches     = false
    custom_branch_policies = true
  }
}

resource "github_repository_environment_deployment_policy" "pages_tags" {
  repository  = local.github_repository
  environment = github_repository_environment.pages.environment
  tag_pattern = "pages-*"
}

# The state bucket's S3 credentials are the token's id and the SHA-256 of its value, as a
# developer's are of theirs (README.md).
resource "github_actions_environment_variable" "ci" {
  for_each = {
    CLOUDFLARE_ACCOUNT_ID = local.account_id
    AWS_ACCESS_KEY_ID     = cloudflare_account_token.ci.id
  }
  repository    = local.github_repository
  environment   = github_repository_environment.pages.environment
  variable_name = each.key
  value         = each.value
}

resource "github_actions_environment_secret" "cloudflare_api_token" {
  repository  = local.github_repository
  environment = github_repository_environment.pages.environment
  secret_name = "CLOUDFLARE_API_TOKEN"
  value       = cloudflare_account_token.ci.value
}

resource "github_actions_environment_secret" "aws_secret_access_key" {
  repository  = local.github_repository
  environment = github_repository_environment.pages.environment
  secret_name = "AWS_SECRET_ACCESS_KEY"
  value       = sha256(cloudflare_account_token.ci.value)
}
