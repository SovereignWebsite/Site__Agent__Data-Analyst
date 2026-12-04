#!/usr/bin/env bash
# Run the check the CI runs (.github/workflows/signers.yml), here, before you push. A home has no website, so this is
# the signer rule only: every commit not yet on origin/dev has one Agent: trailer, the full agent id, signed by that
# agent's live key, with its Claude-Session. A refused commit cannot be cleared by a later one, and dev cannot be
# rewritten, so catch it here before it is pushed. Without a GitHub token a person's own GitHub-verified commit cannot
# be confirmed here; the CI still checks it.
#   bash tools/check.sh
# Seeded by SovereignWebsite__IaC.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
printf '\n== signers\n'
base=$(git rev-parse -q --verify '@{upstream}' 2>/dev/null || git rev-parse -q --verify origin/dev 2>/dev/null || true)
if [ -n "$base" ]; then env -u GH_TOKEN -u REPO SIGNERS_LOCAL=1 node .github/ci/signers.mjs "$(git merge-base "$base" HEAD)" HEAD
else echo "No origin/dev here: signers skipped (the CI still checks every commit)."; fi
printf '\nAll checks passed.\n'
