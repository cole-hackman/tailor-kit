# State

## Now
- Public kit: resume pipeline (Python + LaTeX), Electron app in `app/`,
  tracker page in `tracker/`.
- Latest work: desk setup guide (`docs/desk-setup.md`), MIT license.
- Checks, CI, a stop hook and deny rules added 2026-12-21.

## Next
- After the `check` job has run on `main`, require a PR and `check` there.

## Decisions
- Masters are frozen; tailor in `resumes/tailored/` (`AGENTS.md` rule 5).
- The tracker is append-only through `scripts/tracker_append.py` (rule 8).
- The candidate submits every application (rule 9).

## Landmines
- The repo is public: no real candidate or application data in any file.
- `resumes/master/` is not edit-denied, because a new candidate's first run
  writes it; `make check` fails on unstaged master changes.
- `applications/tracker.csv` is edit-denied, so first-run step 7 (remove the
  example row) has to be done by hand.
- `make example` needs `tectonic` and is not part of `scripts/check.sh`.

## Verify
- `bash scripts/check.sh` (Python tests, app type check, this file's length).
- With `tectonic` installed: `make example` must end with `AUDIT PASS`.
