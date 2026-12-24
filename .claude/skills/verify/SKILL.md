---
name: verify
description: Verify a change to tailor-kit by running the pipeline on the fictional candidate, looking at the PDF, and trying to get bad input past the checks. Use before finishing any change to scripts/, the LaTeX templates, the masters or config. Skip for docs-only changes.
---

Run from the repo root. Needs tectonic, Python 3.10+, Node and `pdftoppm`
(`brew install poppler`). Everything here uses the fictional candidate Avery
Quinn and the Example Co posting.

**Never, while verifying:** click Submit or run `/fill` on a real form; run
`/apply` or `/tailor-new` on a real candidate's files; fetch a job site
(`/scrape`, `scripts/liveness.py`, `scripts/jobfeed/run.py`); read mail
(`mailsync.py`, `mailcode.py`); write to the Desk; edit
`applications/tracker.csv`; commit a real person's data (this repo is public).

If `config/candidate.json` no longer names Avery Quinn, this is a real
candidate's copy: run step 1 only and say so.

## 1. Set up and run every check

```bash
python3 -m venv .venv && . .venv/bin/activate && python3 -m pip install -q -r requirements.txt
ELECTRON_SKIP_BINARY_DOWNLOAD=1 bash scripts/check.sh
```

Expect `scripts/check.sh: all checks passed`.

## 2. Run the pipeline end to end

```bash
. .venv/bin/activate && make example
```

Expect `AUDIT PASS`. pypdf's "fontTools is required" warnings are noise.

## 3. Cover letter

```bash
. .venv/bin/activate
d="1 Pending Submission/Example Co/Software Engineer Intern"
python3 scripts/verify-answers.py --text examples/cover-letter.cited.md
python3 scripts/cover_letter.py examples/cover-letter.txt "$d" --address "Example Co|Portland, OR"
```

Expect a PASS and a one-page `Avery_Quinn_Cover_Letter.pdf`.

## 4. Look at the pages

```bash
d="1 Pending Submission/Example Co/Software Engineer Intern"
out=$(mktemp -d)
pdftoppm -r 100 -png "$d/Avery_Quinn_Resume.pdf" "$out/resume"
pdftoppm -r 100 -png "$d/Avery_Quinn_Cover_Letter.pdf" "$out/letter"
ls "$out"/*.png
```

Open both images. One page each, nothing clipped or overlapping, dates aligned
on the right, the changed text actually there. A passing script is not enough.

## 5. Try to break the checks

Run after step 2. It works in a throwaway copy. All three must print `exit 1`.

```bash
. .venv/bin/activate
t=$(mktemp -d) && rsync -a --exclude .git --exclude .venv --exclude app ./ "$t"/ && (
  cd "$t" || exit
  v=resumes/tailored/swe-example-co-software-engineer-intern.tex
  d="1 Pending Submission/Example Co/Software Engineer Intern"
  cp "$v" good.tex

  # invented number on the resume
  sed -i.bak 's/140 pytest/9999 pytest/' "$v"
  python3 scripts/audit.py swe-example-co-software-engineer-intern "$d" "Example Co" "Software Engineer Intern" 2>/dev/null | grep "numbers in neither"
  python3 scripts/audit.py swe-example-co-software-engineer-intern "$d" "Example Co" "Software Engineer Intern" >/dev/null 2>&1; echo "exit $?"

  # second page
  cp good.tex "$v"
  sed -i.bak 's/^\\section{Projects}/\\newpage\\section{Projects}/' "$v"
  python3 scripts/check-resume.py "$v" 2>&1 | grep "FAIL: 2 pages"; echo "exit $((1 - $?))"

  # invented number in a letter
  printf 'I wrote 9999 pytest cases around that parser [CUR-AL-03].\n' > bad.md
  python3 scripts/verify-answers.py --text bad.md; echo "exit $?"
)
rm -rf "$t"
```

## By area

- `tracker/`: `bash tracker/build.sh` must print `built internship-desk.html`.
  The page needs the claude.ai artifact runtime, so it isn't exercised here.
- `app/` (optional Electron editor): step 1 type-checks it. Nothing here
  launches it, so say the app was not run.
- `apply/adapters/`: step 1 runs `scripts/test_interlock.py` against a local
  page. Never test an adapter on a real form.

## Report

The commands you ran, what each printed, what you saw on the rendered pages,
and what you did not test. If a step failed, show the error. The `/apply` and
`variant-plan` wording judgment is not covered by any of this.
