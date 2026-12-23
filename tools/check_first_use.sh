#!/usr/bin/env bash
# First use from a clean clone, exactly as README.md and AGENTS.md say: clone, install from requirements.txt
# into a new venv, run the engine's tests, the example, and the agents', hub's and cj's tests. Works in the
# repository's .cache/first-use/ (never /tmp). Usage: tools/check_first_use.sh [REPO_URL [BRANCH]] (default: origin, its default branch).
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
url="${1:-$(git -C "$root" remote get-url origin)}"
work="$root/.cache/first-use"
rm -rf "$work" && mkdir -p "$work" && cd "$work"
step() { command -v cj >/dev/null && cj step "$1" "$2" --of 7 2>/dev/null || true; echo "== $2"; }
step 1 "clone $url"; git clone -q ${2:+-b "$2"} "$url" repo && cd repo
step 2 "install ($(python3 --version))"; python3 -m venv .venv && . .venv/bin/activate && pip install -q -r requirements.txt
step 3 "engine tests"; (cd research && python -m pytest -rf 2>&1 | grep -E "^FAILED|passed|failed")
step 4 "the example's seeds"; (cd research && python engine.py --domain example/domain.py seed | grep -E '^seed_' \
    && python engine.py --domain example/domain.py register | cut -c1-110)
step 5 "agents tests"; python -m pytest -q -p no:cacheprovider agents/tests | tail -1
step 6 "hub tests"; python -m pytest -q -p no:cacheprovider hub/tests | tail -1
step 7 "cj tests"; python jobs/jobs.py --version && python -m pytest -q -p no:cacheprovider jobs/tests | tail -1
echo "first use: all steps ran"
