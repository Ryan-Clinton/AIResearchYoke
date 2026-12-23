#!/usr/bin/env bash
# First use from a clean clone, exactly as README.md and AGENTS.md say: clone, install from requirements.txt
# into a new venv, run the engine's tests, the example and the agents' tests, and run cj. Works in the
# repository's .cache/first-use/ (never /tmp). Usage: tools/check_first_use.sh [REPO_URL] (default: origin).
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
url="${1:-$(git -C "$root" remote get-url origin)}"
work="$root/.cache/first-use"
rm -rf "$work" && mkdir -p "$work" && cd "$work"
step() { command -v cj >/dev/null && cj step "$1" "$2" --of 6 2>/dev/null || true; echo "== $2"; }
step 1 "clone $url"; git clone -q "$url" repo && cd repo
step 2 "install ($(python3 --version))"; python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt
step 3 "engine tests"; (cd research && ../.venv/bin/python -m pytest 2>&1 | tail -1)
step 4 "the example's seeds"; (cd research && ../.venv/bin/python engine.py --domain example/domain.py seed | grep -E '^seed_' \
    && ../.venv/bin/python engine.py --domain example/domain.py register | cut -c1-110)
step 5 "agents tests"; .venv/bin/python -m pytest -q -p no:cacheprovider agents/tests | tail -1
step 6 "cj"; .venv/bin/python jobs/jobs.py --version
echo "first use: all steps ran"
