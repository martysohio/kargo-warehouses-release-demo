# Kargo: dev builds vs. release builds with two Warehouses

A working demo of this customer question:

> We tag test builds `vX.Y.Z-<branch>.<PIPELINEID>.<hash>` and deploy them to dev
> automatically. A dev build that is healthy in dev must **not** become
> promotable to prod. Only a release build (`vX.Y.Z`), after it is deployed to
> dev and passing, may be promoted to prod.

Images are built by GitHub Actions and hosted on GHCR. Argo CD and Kargo run on
the Akuity Platform.

## Pipeline

```
  GitHub Actions                              Kargo project "release-demo"
  ──────────────                              ────────────────────────────

  push to any branch ─▶ v1.2.0-dev.42.g1a2b3c4 ─▶ [dev-builds] ─────▶ dev ─────▶ release
                                                                     auto,      manual
                                                                     verified   (the control)
                                                                                   │
  release.yaml ◀──────────────── dispatched by the release Stage ──────────────────┘
       │                         (or by pushing git tag v1.2.0)
       ▼
  v1.2.0-prod ─────────────────────────────────▶ [release-builds] ──▶ uat ───────▶ prod
                                                                     auto,        manual, verified,
                                                                     verified     GitHub Release
```

| Stage | Takes Freight from | Promotion | What it does |
|---|---|---|---|
| **dev** | `dev-builds`, directly | automatic | Deploys the image to `release-demo-dev`, then runs the `healthcheck` AnalysisTemplate |
| **release** | `dev-builds`, only after it's **verified in dev** | **manual** | The release control. Cuts `vX.Y.Z-prod` from that exact image (no deployment) |
| **uat** | `release-builds`, directly | automatic | Deploys to `release-demo-uat`, then runs the `healthcheck` AnalysisTemplate |
| **prod** | `release-builds`, only after it's **verified in uat** | **manual** | Deploys to `release-demo-prod`, creates the GitHub Release `vX.Y.Z`, then runs the `healthcheck` AnalysisTemplate |

The two lanes only meet at the release Stage. In the Kargo UI, dev builds
stay on the top row (dev → release) and release builds on the bottom row
(uat → prod).

Why a dev build can never reach uat or prod: neither requests the `dev-builds`
origin. No verification or approval setting is involved; their
`requestedFreight` simply doesn't include it.

Why a release build was verified in dev first: the only way Kargo produces a
`-prod` tag is the release Stage, and it only accepts dev builds already
verified in dev. The `-prod` image is that same digest, verified again in uat
before prod.

### Build once, promote the artifact
`release.yaml` never rebuilds. It adds the tag `vX.Y.Z-prod` to the **same
digest** as the dev build that was verified, and pushes git tag `vX.Y.Z`. The
app page therefore shows "Built as v1.2.0-dev.42.g1a2b3c4" in prod. That's
deliberate: it's the exact artifact that was tested.

### Tag formats
| Kind | Format | Example | Warehouse |
|---|---|---|---|
| Dev / test build | `vX.Y.Z-dev.<run>.g<sha7>` | `v1.2.0-dev.42.g1a2b3c4` | `dev-builds` |
| Release build | `vX.Y.Z-prod` | `v1.2.0-prod` | `release-builds` |

`X.Y.Z` comes from [`app/VERSION`](app/VERSION). The `g` before the sha keeps
the tag valid semver (an all-digit sha with a leading zero is not). Both formats
are semver pre-releases, so both Warehouses use the constraint `>=0.0.0-0` and
split the tags with `allowTagsRegexes`.

## Repository layout

| Path | What |
|---|---|
| `app/` | Tiny Python web app: `/` shows env and build, `/healthz` is the verification target |
| `.github/workflows/build-dev.yaml` | Push to any branch (changes under `app/`) → multi-arch `vX.Y.Z-dev.N.gSHA` image |
| `.github/workflows/release.yaml` | Retags a dev build as `vX.Y.Z-prod` and pushes git tag `vX.Y.Z` |
| `deploy/` | Kustomize base and `dev`/`uat`/`prod` overlays. On `main` the tag is a placeholder: each promotion renders `deploy/` onto branch `env/<stage>` and sets the tag there |
| `argocd/applications.yaml` | `release-demo-dev`, `release-demo-uat` and `release-demo-prod` on the `general-demo` cluster, tracking `env/dev`, `env/uat` and `env/prod` |
| `kargo/` | Project, Warehouses, AnalysisTemplate, PromotionTask, Stages |
| `scripts/create-secrets.sh` | Creates the Kargo git and GitHub API Secrets from one PAT |
| `scripts/new-dev-build.sh` | Pushes a trivial change under `app/` to trigger a dev build (`--broken` for a failing one) |

## Setup

Prerequisites: `kargo` CLI logged in to the Kargo instance, and an Argo CD
instance with the `general-demo` cluster and the Kargo agent connected to it.
The agent must be the default shard, so AnalysisRuns can reach the in-cluster
Service.

1. **First image.** Push `main`. `build-dev` publishes the first dev image.
2. **Make the GHCR package public** (once): GitHub → Packages →
   `release-demo-app` → Package settings → Change visibility → Public. Kargo and
   the cluster then pull without credentials.
3. **Argo CD Applications:**
   ```sh
   argocd app create -f argocd/applications.yaml   # or apply via the Akuity UI/API
   ```
   Each app tracks a branch `env/<stage>`, which must exist first:
   `for e in dev uat prod; do git push origin main:refs/heads/env/$e; done`
4. **Kargo:**
   ```sh
   kargo apply -f kargo/00-project.yaml
   GITHUB_TOKEN=github_pat_... ./scripts/create-secrets.sh
   kargo apply -f kargo/01-warehouses.yaml -f kargo/02-analysis-template.yaml \
               -f kargo/03-promotion-task.yaml -f kargo/04-stages.yaml
   ```
   The token: a fine-grained PAT for this repo with **Contents: read/write**
   and **Actions: read/write**.

## Demo script

1. **A dev build deploys to dev only.**
   `./scripts/new-dev-build.sh` (works on any branch). Within about 5 minutes
   (the Warehouse polling interval; click **Refresh** on the Warehouse to skip
   the wait), `v1.0.0-dev.N.gSHA` appears in `dev-builds`, auto-promotes to dev
   and is verified. It's a candidate for **release**, but **uat and prod have
   nothing to promote**.
2. **A broken build stops at dev.**
   `./scripts/new-dev-build.sh --broken`. It deploys to dev, `/healthz`
   returns 503 and verification fails, so it never becomes a candidate for
   release. Run `./scripts/new-dev-build.sh --fixed` to recover.
3. **Cut a release from Kargo.**
   Promote a verified dev build to **release**. The promotion checks that
   `v1.0.0` isn't released yet, dispatches `release.yaml`, and waits for git
   tag `v1.0.0`. `v1.0.0-prod` then shows up in `release-builds`.
4. **The release build deploys to uat.**
   `v1.0.0-prod` auto-promotes to uat and is verified. It's now a candidate
   for prod.
5. **Promote it to prod.**
   Promote `v1.0.0-prod` to **prod** by hand. That deploys it, creates the
   GitHub Release `v1.0.0`, and verifies it.
6. **Next version.** Bump `app/VERSION` (e.g. `1.1.0`) and push. Trying to
   cut a version that already exists fails at `check-unreleased` with a clear
   message.

**Alternative release path (the customer's current flow).** Push a git tag on
a commit that already has a dev build:
`git tag v1.1.0 <sha> && git push origin v1.1.0`. `release.yaml` finds that
commit's newest dev build and tags it `v1.1.0-prod`. From there it's the same
as step 4. Note this path skips the release Stage, so nothing checks that the
dev build was verified in dev (uat still verifies it before prod).

## Caveats
- **A branch per Stage, not a shared `main`.** If the Argo CD apps all
  tracked `main`, a prod promotion would move `main` and leave the other apps
  behind the revision their last promotion recorded. Kargo would then mark
  them Unhealthy (this happened during the first run). Rendering onto
  `env/<stage>` avoids that and keeps Kargo's commits off `main`.
- **Warehouses poll every 5 minutes on this instance**, even with
  `interval: 1m`: the controller enforces a minimum. Refresh the Warehouse, or
  add a GitHub webhook receiver, for instant pickup.
- **Auto-promotion holds.** Manually promoting older Freight to dev (a
  rollback) puts an auto-promotion hold on dev. New builds then stop
  deploying until you promote the newest Freight by hand.
- **A `vX.Y.Z-prod` tag pushed by hand still has to pass uat** before prod,
  but it skips dev and release. Restrict who can push `-prod` tags to the
  registry (here, only `release.yaml` has a token that can).
