# DataKnife GitHub workflows

![Reusable GitHub Actions workflows](docs/assets/github-workflows-hero.jpg)


Reusable **workflows** (`workflow_call`) and a **composite action** shared across DataKnife repositories (game server containers, GitLab mirrors, security scans, GitLab CI lint).

## Consumers

Pin a **tag** (for example `v1`) in caller repos; avoid floating `@main` in branch protection once stable. `@main` is fine until the first tag for newer workflows (e.g. GitLab CI lint).

```yaml
jobs:
  verify:
    uses: DataKnifeAI/github-workflows/.github/workflows/reusable-game-server-ci.yml@v1
    secrets: inherit
```

### Lint GitLab CI (yamllint / duplicate keys)

Catches YAML footguns—especially **duplicate job keys**, which GitLab silently keeps the last of—without a GitLab token. Shared config: `.yamllint-gitlab-ci.yml` (`key-duplicates` on; style rules off).

**Freya** is the first caller: thin path-filtered workflow → this reusable `@main` for `.gitlab-ci.yml` and `legacy/.gitlab-ci.yml`.

Other repos:

```yaml
jobs:
  lint-gitlab-ci:
    uses: DataKnifeAI/github-workflows/.github/workflows/reusable-lint-gitlab-ci.yml@main
    with:
      path: .gitlab-ci.yml
      # optional: space-separated, e.g. ".gitlab-ci.yml legacy/.gitlab-ci.yml"
      # optional: config_path: .yamllint-gitlab-ci.yml  # local override; else shared @main
```

## Contents

| Path | Purpose |
|------|---------|
| `.github/actions/verify-game-server` | Shellcheck, Hadolint (configurable), Markdownlint, Yamllint, `kubectl kustomize` |
| `.github/actions/push-gitlab-mirror` | Shared **git push** to `gitlab.com/{path}.git` with oauth2 token |
| `reusable-game-server-ci.yml` | Single **Verify** job for PRs and `main` |
| `reusable-game-server-mirror.yml` | Verify gate + optional push to GitLab mirror on `main` |
| `reusable-gitlab-mirror-push.yml` | Reusable **push-only** mirror (call after your CI jobs succeed) |
| `reusable-lint-gitlab-ci.yml` | Yamllint GitLab CI YAML (`key-duplicates`); Freya + other callers |
| `.yamllint-gitlab-ci.yml` | Shared yamllint config for GitLab CI files |
| `reusable-game-server-security.yml` | Build image + Trivy SARIF upload (GitHub Security tab) |
| `.github/actions/sayagaki-review` | Optional composite; the reusable workflow inlines the same scripts |
| `reusable-sayagaki-review.yml` | Reusable review + GitHub publish (hosted API, no pip install) |

For **mirror** workflows on pull requests, `GITLAB_TOKEN` may be absent; the reusable workflow declares that secret as **optional** so the verify gate still runs. The push job only runs on `main` and will fail there if the token is missing.

## Inputs (Sayagaki review)

- `runner` (default `dkai-nprd`), `url`, `again`, `approve`, `review_drafts`
- Secret `SAYAGAKI_API_TOKEN`; optional secret `SAYAGAKI_GH_APP_PRIVATE_KEY` plus variable `SAYAGAKI_GH_APP_ID` so publish runs as `dkai-sayagaki[bot]` and can resolve threads (needs Contents write on the App install). Callers usually set repo/org variable `SAYAGAKI_URL`.
- `sayagaki_repository` / `sayagaki_ref` are ignored (kept so older callers still validate). The publisher is `scripts/sayagaki_ci.py` in this repository, checked out at `github.workflow_sha`. Product jobs do **not** pip-install Sayagaki.

Copy `docs/examples/sayagaki-review.yml` to `.github/workflows/review.yml`. Pin `uses:` to `@main` until `sayagaki-v1` exists, then pin that tag (do not move game-server `v1` for this). Set org Actions secret `SAYAGAKI_API_TOKEN`, org secret `SAYAGAKI_GH_APP_PRIVATE_KEY`, and org variables `SAYAGAKI_URL=http://sayagaki.sayagaki.svc.cluster.local` and `SAYAGAKI_GH_APP_ID`. Pass both secrets from the caller (or `secrets: inherit`). Do not copy tokens from another checkout. Wait until nprd has three Ready reviewers before enabling the caller on product repos.

Review talks to the hosted Sayagaki **HTTP API** (`POST /v1/review`). Publish talks to **GitHub REST + GraphQL**. Neither uses MCP (laptop MCP is a different caller).

## Inputs (CI / mirror verify)

- `hadolint_dockerfile` (default `Dockerfile`)
- `hadolint_dockerfile_secondary` (default empty; set e.g. `Dockerfile.staging` for Windrose)
- `hadolint_failure_threshold` (default `error`)
- `markdownlint_config`, `yamllint_config` (defaults match game-server repos)
- `kustomize_path` (default `deploy`; set empty string to skip)

## Adding a new consumer repo

1. Copy `.markdownlint.jsonc` / `.yamllint.yml` patterns from an existing game server repo (or override via inputs).
2. Add a workflow that `uses:` the reusable workflow with `secrets: inherit` where needed.
3. For mirrors, pass `gitlab_mirror_path` and ensure `GITLAB_TOKEN` exists on the caller repo.

## License

MIT — see `LICENSE`.
