#!/usr/bin/env bash
# Simulates a developer pushing work: commits a trivial change under app/ on
# the current branch and pushes it, which runs build-dev.yaml and produces
# a vX.Y.Z-dev.N.gSHA image.
#
#   ./scripts/new-dev-build.sh            normal build
#   ./scripts/new-dev-build.sh --broken   build whose /healthz fails, to show a
#                                         failed verification in dev
#   ./scripts/new-dev-build.sh --fixed    remove the breakage again
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

case "${1:-}" in
  --broken) echo "remove this file to fix /healthz" > app/BREAK_HEALTHCHECK; msg="app: break /healthz (demo)";;
  --fixed)  git rm -q --ignore-unmatch app/BREAK_HEALTHCHECK; rm -f app/BREAK_HEALTHCHECK; msg="app: fix /healthz";;
  "")       date -u +%Y-%m-%dT%H:%M:%SZ > app/BUILD_STAMP; msg="app: new build $(cat app/BUILD_STAMP)";;
  *)        echo "usage: $0 [--broken|--fixed]" >&2; exit 2;;
esac

git add -A app
git commit -q -m "$msg"
git push -q "${PUSH_REMOTE:-origin}" HEAD
echo "Pushed $(git rev-parse --short=7 HEAD) on $(git branch --show-current): $msg"
echo "Watch the build:  gh run watch \$(gh run list -w build-dev -L1 --json databaseId -q '.[0].databaseId')"
