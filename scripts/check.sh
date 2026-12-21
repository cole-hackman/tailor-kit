#!/bin/bash
# Every check to run before a pull request. Works on macOS and Ubuntu from a
# fresh clone and needs no secrets. `make example` is left out: it needs tectonic.
cd "$(dirname "$0")/.." || exit 2
logs="$(mktemp -d)" || exit 2
trap 'rm -rf "$logs"' EXIT
fail=()
run() {
  local name="$1"; shift
  if "$@" >"$logs/$name.log" 2>&1 </dev/null; then
    echo "ok   $name"
  else
    echo "FAIL $name"; tail -n 30 "$logs/$name.log"; fail+=("$name")
  fi
}

# Python packages go into .venv only when the current python3 lacks them.
[ -f .venv/bin/activate ] && . .venv/bin/activate
has_modules() { python3 -c "import pypdf, playwright" >/dev/null 2>&1; }
install_modules() {
  python3 -m venv .venv && . .venv/bin/activate && python3 -m pip install -q -r requirements.txt
}
has_modules || run python-deps install_modules

# scripts/test_interlock.py drives headless Chromium.
has_browser() {
  python3 -c "from playwright.sync_api import sync_playwright
with sync_playwright() as p: p.chromium.launch().close()" >/dev/null 2>&1
}
install_browser() {
  if [ "$(uname)" = Linux ]; then
    python3 -m playwright install --with-deps chromium || python3 -m playwright install chromium
  else
    python3 -m playwright install chromium
  fi
}
has_browser || run chromium-install install_browser

run python-tests make check

if [ ! -d app/node_modules ]; then
  # Type checking does not need the Electron binary on throwaway machines.
  if [ "$CI" = true ] || [ "$CLAUDE_CODE_REMOTE" = true ]; then export ELECTRON_SKIP_BINARY_DOWNLOAD=1; fi
  run app-install bash -c 'cd app && npm ci --no-audit --no-fund'
fi
run app-typecheck bash -c 'cd app && npm run typecheck'

state_length() { [ ! -f STATE.md ] || [ "$(wc -l < STATE.md)" -le 60 ]; }
run state-length state_length

if [ ${#fail[@]} -gt 0 ]; then echo "Failed: ${fail[*]}"; exit 1; fi
echo "scripts/check.sh: all checks passed"
