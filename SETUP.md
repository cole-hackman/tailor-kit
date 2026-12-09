# Setup

From a fresh clone to your first tailored resume. Plan on an hour, most of it
writing your catalog.

## 1. Requirements

| Tool | Why | Install (macOS) |
|---|---|---|
| tectonic | Compiles the LaTeX resumes and cover letters | `brew install tectonic` |
| Python 3.10+ | Every script | `brew install python` |
| pypdf | Page counts and PDF text checks | `python3 -m pip install pypdf` |
| Claude Code | Runs `/apply`, `/tailor-new`, `/fill` and the skills | [claude.com/claude-code](https://claude.com/claude-code) |
| Node 18+ | Only for the optional Electron app in `app/` | `brew install node` |

On Linux, tectonic and Node come from your package manager or their install
scripts; `pdflatex` also works for `check-resume.py` if tectonic isn't there.

Check the copy works before changing anything:

```bash
make check
```

```bash
make example
```

`make example` should end with `AUDIT PASS` and leave a resume, .txt and
posting in `1 Pending Submission/Example Co/Software Engineer Intern/`.

## 2. Tell it who you are

Edit `config/candidate.json`:

- `name`, `contact`: what goes in the resume and cover-letter header.
- `file_prefix`: sent files become `<prefix>_Resume.pdf`,
  `<prefix>_Cover_Letter.pdf`. Use your name, e.g. `Jordan_Lee`.
- `masters`: paths to your SWE and PM masters. One track only? Point both at
  the same file.
- `bounds`: claims an entry must never make (for example, work that never
  reached production). `verify-answers.py` fails sentences that break them.
- `audit_watchlist`: words that make `audit.py` print a REVIEW line when a
  variant adds them.

## 3. Fill in your catalog

`resumes/catalog.md` is the only place facts come from. The example shows the
format; replace it section by section:

- **§1 Rules.** Keep §1a (bullet and layout rules) unless you want different
  limits. Add a §1d for any entry with constraints (an NDA, a project that
  never launched).
- **§2 Header and education.** Contact, school, dates, GPA.
- **§3 Roles, §4 Projects.** One `###` heading per entry. Each bullet is one
  line:

  ```
  - CUR-AC-01 `Bullet text exactly as LaTeX.` [CURRENT MASTER: swe, pm]
  - BENCH-AC-01 `A bullet not on a master.` [BENCH] [attestation: Your Name, 2027-01-15]
  ```

  Facts with no bullet yet are plain lines with an attestation tag. Keep
  numbers next to their source.
- **§5 Skills → evidence.** Every skill you list, and where it was used.
- **§6 Needs my input.** Open questions. Nothing here goes on a page.

Check what's citable:

```bash
python3 scripts/catalog_ids.py --eligible
```

## 4. Write your two masters

Copy `resumes/master/resume_swe.tex`, keep everything above
`\begin{document}`, and replace the body with your header, education,
`[CURRENT MASTER]` bullets and skills. Then:

```bash
python3 scripts/check-resume.py resumes/master/resume_swe.tex
```

Fix every SHORT or LONG line until it prints `OK`. Do the same for the PM
master. From here on, the masters are frozen: tailor in variants.

## 5. Form answers and cleanup

- Replace the values in `answers.md` with yours. Leave eligibility questions
  as `confidence: ask` so `/fill` always asks you.
- Delete the example: `resumes/tailored/swe-example-co-software-engineer-intern.*`,
  `jobs/example-co-software-engineer-intern.md`, `examples/`, the
  `Example Co` row in `applications/tracker.csv` (keep the header), and the
  `1 Pending Submission/Example Co` folder.

## 6. Your first variant

1. Save a posting from the employer's careers page to
   `jobs/<company>-<role>.md`, with the URL on the first line.
2. In Claude Code, from the repo root: `/apply jobs/<company>-<role>.md`.
3. Open the PDF it files in `1 Pending Submission/<Company>/<Role>/` and read
   it. Read every NEW WORDS line `audit.py` printed.
4. Apply, then `/outcome <Company> applied`.

## 7. Optional: Outlook mail

`/outlook-sync` (tracker updates from job mail) and verification codes for
`/fill` read Outlook through Microsoft Graph with delegated Mail.Read.

1. Register an app in Microsoft Entra: personal accounts, public client flows
   on, delegated Mail.Read only. Step by step in
   [docs/mailcode-setup.md](docs/mailcode-setup.md).
2. Copy `.env.example` to `.env` and set `MAILCODE_CLIENT_ID` (or save it in
   `~/.config/mailcode/config.json` as that doc shows). Export it before
   running the scripts:

   ```bash
   set -a && . ./.env && set +a
   ```

3. Sign in once; the token cache lives at `~/.config/mailcode/token.json`,
   outside the repo:

   ```bash
   python3 scripts/mailcode.py login
   ```

4. Check it: `python3 scripts/mailsync.py check` prints `ok`.

No IDs or tokens belong in the repo. `.env` is git-ignored.

## 8. Optional: the Desk

A private claude.ai artifact that tracks your applications, ranks new postings
each morning and queues roles for `/tailor`. Claude only; skip it with another
agent. Build, publish and schedule it per
[docs/desk-setup.md](docs/desk-setup.md).
