Read and follow [AGENTS.md](AGENTS.md). It holds the trust rules and the Ship policy.

## What this is

tailor-kit tailors a one-page LaTeX resume to a job posting using only facts
in `resumes/catalog.md`, then checks the output. The repo is public.

## Stack

Python 3.10+ scripts with tectonic for PDFs, an optional Electron + TypeScript
editor in `app/`, and a plain JS artifact page in `tracker/`.

## Commands

```bash
python3 -m venv .venv && . .venv/bin/activate && python3 -m pip install -q -r requirements.txt
bash scripts/check.sh      # Python tests, app type check, STATE.md length
make example               # compile, file and audit the fictional example
bash tracker/build.sh      # build the tracker page
```

## Conventions

- Names and master paths come from `config/candidate.json` via
  `scripts/candidate.py`; don't hardcode them in scripts.
- Tests are `scripts/test_*.py`, run as plain scripts by `make check`.
- Checking scripts print `OK`, `PASS` or `FAIL` and exit non-zero on failure.

State and decisions: [STATE.md](STATE.md). To check a change, use
[.claude/skills/verify](.claude/skills/verify/SKILL.md).
