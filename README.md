# DataKnife GitHub workflows

![Reusable GitHub Actions workflows](docs/assets/github-workflows-hero.jpg)

Shared **GitHub** workflows (lint / test / build / review / mirror) and **GitLab**
templates (publish / deploy). Edit here; product repos are thin callers.

Pin a **tag** in callers once a family is stable (`go-v1`, `harbor-v1`). `@main`
until then. Do not SHA-pin while tracking `@main`.

## Split

| Where | Jobs | Not |
| --- | --- | --- |
| **GitHub** | `lint`, `test`, `build` (compile only), `review`, `mirror` | Docker/Harbor, cluster apply |
| **GitLab** | `publish` (BuildKit + Harbor), `deploy` (kubectl) | Language tests (already ran on GitHub) |

Do not lint or test twice. Do not wait on mirror, Trivy, or e2e for review.
`wait_for` is the check titles after reusable wrapping (`go / lint, go / test`).
Do not wait on mirror, Trivy, or e2e.

## Names

| File | Purpose |
| --- | --- |
| `go.yml` | golangci-lint, `go test`, `go build` |
| `python.yml` | ruff (+ optional mypy), pytest. No separate build. |
| `rust.yml` | fmt+clippy, `cargo test`. No extra build. |
| `node.yml` | npm lint, test, build |
| `yaml.yml` | yamllint of given paths |
| `lint-k8s.yml` | Hadolint, shellcheck, markdown, yaml, kustomize |
| `lint-gitlab-ci.yml` | GitLab CI duplicate keys |
| `mirror.yml` | Push to GitLab on `main` |
| `sayagaki-review.yml` | Hosted review (`review.yml` is an alias) |
| `gitlab/publish.yml` | Harbor BuildKit |
| `gitlab/deploy.yml` | `kubectl set image` + rollout |
| `.github/actions/push-gitlab-mirror` | git push helper |
| `.github/actions/wait-for-checks` | Poll named checks |
| `.github/actions/sayagaki-review` | Review + GitHub publish |
| `.github/actions/verify-game-server` | Used by `lint-k8s.yml` |

Old `reusable-*` paths stay so existing `@main` / `@v1` callers keep resolving.
They are **copies**, not nested `uses:`, so check titles do not gain an extra
prefix. `reusable-game-server-mirror.yml` and `reusable-game-server-security.yml`
stay as the combined leftover files (nobody uses them today).

## GitHub caller

Two workflow files (review cannot `needs:` a job in another file; comment
commands must not re-run tests):

`.github/workflows/ci.yml`

```yaml
name: CI
on:
  push:
    branches: [main]
  pull_request:

jobs:
  go:
    uses: DataKnifeAI/github-workflows/.github/workflows/go.yml@main
  mirror:
    needs: [go]
    uses: DataKnifeAI/github-workflows/.github/workflows/mirror.yml@main
    secrets: inherit
    with:
      gitlab_mirror_path: dk-raas/dkai/game-servers/palworld-operator
```

`.github/workflows/review.yml` — copy `docs/examples/sayagaki-review.yml` and set:

```yaml
      wait_for: go / lint, go / test
```

Turn **off** jobs you do not need (`build: false` on Go libraries, `lint: false`
if a language has no linter yet). Ubuntu only. One language version unless the
repo actually needs a matrix.

Freya GitLab CI lint:

```yaml
jobs:
  lint-gitlab-ci:
    uses: DataKnifeAI/github-workflows/.github/workflows/lint-gitlab-ci.yml@main
    with:
      path: .gitlab-ci.yml
```

## GitLab caller

Mirror this repo to `dk-raas/dkai/devops/github-workflows`, then:

```yaml
include:
  - project: dk-raas/dkai/devops/github-workflows
    file: /gitlab/publish.yml
    # add /gitlab/deploy.yml only when this repo applies to a cluster from GitLab

variables:
  IMAGE_NAME: palworld-operator
  # K8S_NAMESPACE / DEPLOYMENT_NAME required for deploy.yml
```

Harbor credentials stay group CI vars on `dk-raas/dkai`. Do not add GitHub
`HARBOR_*` secrets. Game operators usually **publish only**; GitOps applies.
Freya faceless / High Command blue-green stay in-repo until they match
`deploy.yml`.

## Enablement

A repo with product code gets GitHub lint + test + review. Add GitHub **build**
when there is a compile or frontend bundle. Add **mirror** when a GitLab project
exists. Add GitLab **publish** when there is a container. Add **deploy** only
when GitLab (not GitOps) rolls the cluster.

Pages, Dependabot auto-approve, Kind e2e, and private GitHub Free repos stay
local.

## Sayagaki

Copy `docs/examples/sayagaki-review.yml`. Pin `uses:` to `@main` until
`sayagaki-v1`. Set `sayagaki_ref: ${{ vars.SAYAGAKI_REF || 'main' }}` on product
callers (dogfood sayagaki hardcodes `main`). Org secret `SAYAGAKI_API_TOKEN`,
org secret `SAYAGAKI_GH_APP_PRIVATE_KEY`, org variable
`SAYAGAKI_URL=http://sayagaki.sayagaki.svc.cluster.local`.

Review talks to the hosted Sayagaki HTTP API (`POST /v1/review`). Publish talks
to GitHub REST + GraphQL via `sayagaki github-publish`. Comment events use
`github-command`. Do not copy an in-repo `publish-dispatch` job.

## Inputs (k8s lint)

- `hadolint_dockerfile` (default `Dockerfile`)
- `hadolint_dockerfile_secondary` (default empty)
- `hadolint_failure_threshold` (default `error`)
- `markdownlint_config`, `yamllint_config`
- `kustomize_path` (default `deploy`; empty skips)

## License

MIT — see `LICENSE`.
