# DataKnife GitHub workflows

> **Frozen.** New catalog is **[sunobe](https://github.com/DataKnifeAI/sunobe)**
> (素延べ — the drawn-out bar). GitLab include home:
> `dk-raas/dkai/devops/sunobe`. Keep `uses: DataKnifeAI/github-workflows@…`
> until that family migrates. Do not add short-named workflows here.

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
| `.github/actions/sayagaki-review` | Hosted Sayagaki diff review + GitHub pull request submission |
| `.github/actions/wait-for-checks` | Poll GitHub check runs until named lint/test jobs succeed |
| `sayagaki-review.yml` | **Sayagaki review** job for pull requests (nprd runner, `SAYAGAKI_API_TOKEN`, org App token for publish) |
| `reusable-sayagaki-review.yml` | Alias that calls `sayagaki-review.yml@main` so existing `@main` callers keep resolving |

For **mirror** workflows on pull requests, `GITLAB_TOKEN` may be absent; the reusable workflow declares that secret as **optional** so the verify gate still runs. The push job only runs on `main` and will fail there if the token is missing.

## Inputs (Sayagaki review)

- `sayagaki_repository` (default `DataKnifeAI/sayagaki`)
- `sayagaki_ref` — trusted Sayagaki git ref on `PYTHONPATH` for `github-publish` (a release tag or branch; default `main`; not the pull request head). No pip.
- `runner` (default `dkai-nprd`), `url`, `again`, `approve`, `review_drafts`
- `wait_for` — comma-separated GitHub check names (job name from `gh pr checks`) that must succeed before hosted review. Empty skips the wait. Pull requests only; `@sayagaki` comment commands skip the wait. Callers need `checks: read` (and `actions: read`) on the workflow `permissions:` block.
- `wait_timeout_seconds` (default `1800`)
- Secret `SAYAGAKI_API_TOKEN`; optional secret `SAYAGAKI_GH_APP_PRIVATE_KEY` plus variable `SAYAGAKI_GH_APP_ID` so `github-publish` runs as `dkai-sayagaki[bot]` and can resolve threads (needs Contents write on the App install). Callers usually set repo/org variable `SAYAGAKI_URL`.

Copy `docs/examples/sayagaki-review.yml` to `.github/workflows/review.yml`. Pin `uses:` to `@main` until `sayagaki-v1` exists, then pin that tag (do not move game-server `v1` for this). Set `sayagaki_ref` to `${{ vars.SAYAGAKI_REF || 'main' }}`. Set `wait_for` to the lint and unit-test job names for that repo. Set org Actions secret `SAYAGAKI_API_TOKEN`, org secret `SAYAGAKI_GH_APP_PRIVATE_KEY`, and org variables `SAYAGAKI_URL=http://sayagaki.sayagaki.svc.cluster.local` and `SAYAGAKI_GH_APP_ID`. Pass both secrets from the caller (or `secrets: inherit`). Do not copy tokens from another checkout. Wait until nprd has three Ready reviewers before enabling the caller on product repos.

Review talks to the hosted Sayagaki **HTTP API** (`POST /v1/review`). Publish talks to **GitHub REST + GraphQL** via `sayagaki github-publish` on `pull_request` and `workflow_dispatch` (dispatch looks up the open PR for `github.sha`). Comment events use `github-command`. Do not copy an in-repo `publish-dispatch` job. Neither uses MCP.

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
