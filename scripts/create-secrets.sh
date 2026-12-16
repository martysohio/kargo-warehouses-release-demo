#!/usr/bin/env bash
# Creates the two Secrets the Kargo project needs, from one GitHub token, and
# applies them with the kargo CLI. The rendered Secrets only exist in a temp
# directory; nothing is written into the repo.
#
#   release-demo-git  git credentials: dev/prod push overlay changes to main
#   github            generic credentials: the release Stage calls the GitHub
#                     API (dispatch release.yaml, read tags, create Releases)
#
# Use a fine-grained personal access token limited to this repository with:
#   Contents: Read and write    (push to main, read tags, create Releases)
#   Actions:  Read and write    (workflow_dispatch)
#
# Usage:  GITHUB_TOKEN=github_pat_... ./scripts/create-secrets.sh
set -euo pipefail

: "${GITHUB_TOKEN:?Set GITHUB_TOKEN to a fine-grained PAT for this repository}"
PROJECT=release-demo
REPO_URL=https://github.com/martysohio/kargo-warehouses-release-demo.git

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/secrets.yaml" <<YAML
apiVersion: v1
kind: Secret
metadata:
  name: release-demo-git
  namespace: ${PROJECT}
  labels:
    kargo.akuity.io/cred-type: git
stringData:
  repoURL: ${REPO_URL}
  username: kargo
  password: ${GITHUB_TOKEN}
---
apiVersion: v1
kind: Secret
metadata:
  name: github
  namespace: ${PROJECT}
  labels:
    kargo.akuity.io/cred-type: generic
stringData:
  token: ${GITHUB_TOKEN}
YAML
kargo apply -f "$tmp/secrets.yaml"
