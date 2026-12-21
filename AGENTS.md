# AGENTS.md — running tailor-kit for a user

You are setting up and running a resume pipeline for one person, "the
candidate". Their resumes go to real employers, and every line on them must be
something they can defend in an interview. The rules below are what makes the
output trustworthy; follow them even when a shortcut looks harmless.

## Rules that make the pipeline trustworthy

1. **No invented numbers.** A number on a resume, cover letter or typed
   answer must appear in a master or in `resumes/catalog.md`. If a bullet
   wants a metric and the catalog has none, leave it qualitative or ask the
   candidate. Never estimate, round up, or "add a plausible figure".
2. **Every claim traces to the catalog.** Variants draw from two sources only:
   bullets tagged `[CURRENT MASTER]`, and facts tagged
   `[attestation: <name>, <date>]`. A `[BENCH]` bullet needs an attestation
   tag. Nothing enters a variant from outside the catalog: not from the
   posting, not from the candidate's website, not from your own knowledge.
   Wording may change freely; facts may not. A fact or preference the catalog
   doesn't hold is marked `[CONFIRM]` for the candidate, never written as true.
3. **Facts stay where they are.** Job titles, employers, dates, GPA and
   numbers never move. A tool stays on the entry it was used on. A posting's
   job title never replaces the candidate's real title (`audit.py` checks
   this); the posting's title goes in form fields only.
4. **One page.** Run `python3 scripts/check-resume.py <file.tex>` after every
   edit and fix every SHORT or LONG line. Paste the passing output.
5. **The masters are frozen.** Tailor in variants under `resumes/tailored/`.
   Edit a master only when the candidate says so in the current session.
6. **Bounds hold.** Catalog §1d-style constraints (and the `bounds` in
   `config/candidate.json`) say what an entry may never claim. Respect them in
   bullets, answers and interview prep.
7. **Read NEW WORDS by hand.** `audit.py` and `verify-answers.py` print words
   found in neither a master nor the catalog. A model asked to mirror a
   posting's vocabulary invents claims there. Check each one.
8. **The tracker is append-only.** Every write to
   `applications/tracker.csv` goes through `scripts/tracker_append.py`.
9. **The candidate submits.** `/fill` fills a form and stops. Never click
   Submit, never create accounts, type passwords or solve CAPTCHAs, never read
   the inbox in a browser (mail comes only through `scripts/mailsync.py` and
   `scripts/mailcode.py`). Online-assessment dates come only from the invite.
10. **Secrets stay out of chat and git.** Ask the candidate to put any key or
    ID in `.env` (see `.env.example`) and tell you the variable name.

## First run for a new candidate

1. **Check the tools.** `tectonic --version`, `python3 -c "import pypdf"`.
   Install what's missing (SETUP.md lists the commands).
2. **Prove the copy works** before touching anything: `make check`, then
   `make example`. Both must pass; `make example` ends with `AUDIT PASS`.
3. **Fill in `config/candidate.json`** with the candidate's name, file prefix,
   contact line and master paths. Ask for each value; don't infer them.
4. **Build the catalog.** Ask the candidate for their current resume and any
   sources (offer letters, reviews, repos, project write-ups). Replace the
   example in `resumes/catalog.md` with their roles and projects, one ID per
   bullet, each fact tagged with its source or
   `[attestation: <their name>, <today>]` once they confirm it. Put open
   questions in §6, not on the page. Run `python3 scripts/catalog_ids.py
   --eligible` to see what is citable.
5. **Write the two masters** (`resumes/master/resume_swe.tex`, `resume_pm.tex`)
   from `[CURRENT MASTER]` bullets, keeping the macros and preamble. Run
   `check-resume.py` on each until it prints `OK`. If the candidate wants only
   one track, point both entries in `config/candidate.json` at the same file.
6. **Replace `answers.md`** with the candidate's form answers. Eligibility
   questions stay `confidence: ask`.
7. **Remove the example:** `resumes/tailored/swe-example-co-*`,
   `jobs/example-co-*`, `examples/`, the example tracker row, and the
   `Example Co` role folder.
8. **First variant:** save one posting to `jobs/` (from the employer's careers
   page, source URL on the first line), then run `/apply` on it. Show the
   candidate the rendered PDF before calling it done.

## Before you say a variant is done

- `check-resume.py` passes and the output is pasted.
- `audit.py <slug> "<role folder>" "<Company>" "<Role>"` prints `AUDIT PASS`.
- You read every NEW WORDS line and every watchlist REVIEW line.
- You opened the PDF in the role folder and read it.
- The tracker row exists (`tracker_append.py show "<Company>" "<Role>"`).
- In your report: the master used, every bullet reordered or reworded with its
  catalog ID, confirmation that no fact came from outside the catalog, and any
  posting requirement the catalog can't support (say so; don't write it).

## Ship policy (default set 2026-12-21; maintainer to edit)

For work on this repository's own code and docs, not for a candidate's run.
This repository is public.

- Without asking: commit, push a branch, open a PR, and merge it once the
  required `check` job is green.
- Ask first: anything that sends email or submits an application (rule 9 still
  applies: never click Submit); publishing a release; secrets; changes to
  `resumes/master/`, `resumes/catalog.md` or `config/candidate.json`.
- Never: commit personal or private application data (real names of employers
  applied to, contact details, application records, a real candidate's output);
  force-push to `main`.
- Deploys: nothing deploys from this repo.
- State file: `STATE.md`, 60 lines or fewer. Read it at session start. It is
  public too.
- Checks: `bash scripts/check.sh`.
