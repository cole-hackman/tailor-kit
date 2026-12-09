# Setting up your own Desk

The Desk is an optional claude.ai artifact: a private web page with its own
database that tracks your applications, shows a ranked feed of new postings
each morning, and queues roles for `/tailor`. Everything else in tailor-kit
works without it. `applications/tracker.csv` stays the ledger either way.

You publish your own copy from `tracker/`. Nobody shares a Desk: each one is
private to the account that published it, and its database holds that
person's applications.

## What you need

- A claude.ai account that can publish artifacts.
- Claude Code (desktop app or CLI) signed in to that same account, with the
  artifact tools available. The commands below say `ArtifactData`, the Claude
  Code tool for an artifact's database. Where your session shows the
  claude-artifacts connector instead, `db_get`, `db_list`, `db_query` and
  `db_write` do the same jobs.
- Python 3.10+ for the ranker. No installs.

**Codex and other agents.** The Desk runs only inside claude.ai, and only a
Claude session can read or write its database. With another agent, skip the
Desk: use `/tailor-new` (or its equivalent in your agent) and keep
`applications/tracker.csv` as your only tracker. Nothing in the file-based
pipeline depends on the Desk.

## 1. Build the page

```bash
tracker/build.sh
```

This concatenates `tracker/src/` into `tracker/internship-desk.html`
(git-ignored). Open it in a browser if you like: without claude.ai around it,
it shows its loading screen and nothing else, because the database comes from
the artifact runtime.

Before you build, look at two places:

- `SEASON` at the top of `tracker/src/01-core.js` (default `"Summer 2027"`).
  See [Changing the season](#changing-the-season) if you need another one.
- `DEFAULT_PREFS` in the same file: preferred locations, role-family
  weights, weekly goal. You can also change all of these later from the
  Desk's **Tune** view, so the defaults only matter for the first day.

## 2. Publish it with its database

Ask Claude Code, from the repo root:

> Publish `tracker/internship-desk.html` as a new artifact titled
> "Internship Desk", then declare the capabilities in
> `tracker/capabilities.json` on it.

That declaration is what gives the page a database (`db`), lets it call
Claude for the follow-up and weekly-review drafts (`sample`), read your
name (`user`) and offer CSV/JSON downloads (`downloads`). Its three rules
matter:

| Path | Read | Write | Why |
|---|---|---|---|
| `code` | view | owner | the ranker the daily run executes: only you can change it |
| `secrets` | owner | owner | the job-export credential and your warm-path list |
| `requests` | owner | owner | `/tailor` requests: only you queue them and only your session claims them |

The artifact starts private. Keep it that way: anyone you share it with could
read the parts of the database that the rules leave at `view`.

Put the artifact's URL in `.env`:

```bash
DESK_ARTIFACT_URL=https://claude.ai/artifact/...
```

`/tailor`, the daily run and the sync commands read it from there. It is not
a secret, but it is yours, so it stays out of the repo.

## 3. Seed your profile

The Claude helpers in the Pipeline view (follow-ups, prep briefs, thank-you
notes) and the Outcomes weekly review are grounded in `config/profile`.
Without it they fall back to the fictional Avery Quinn. Ask Claude Code:

> Write `config/profile` in my Desk's database with
> `{"summary": "<one or two sentences: name, school, degree, graduation, what you're looking for>"}`.

Write only what you would put on your resume.

## 4. Load the ranker and schedule the daily run

The morning feed comes from `scripts/jobfeed/`. First make
`scripts/jobfeed/config.py` yours: `PROFILE` (school, degree, graduation,
home city) is what eligibility and location scoring use, and `WARM_TIES`
gives a bonus to companies you have a tie to (the example names Acme
Logistics). Then try it locally:

```bash
python3 scripts/jobfeed/run.py --out /tmp/jobfeed-out
python3 -m unittest scripts/jobfeed/test_jobfeed.py
```

The scheduled run starts in a fresh session with no access to this repo, so
it loads the ranker from the Desk's own database. Pack it and store it:

```bash
python3 scripts/jobfeed/bundle.py > /tmp/jobfeed-bundle.json
```

> ArtifactData `set` `code/jobfeed` on my Desk with
> `file_path=/tmp/jobfeed-bundle.json`.

Repeat both steps whenever you change anything in `scripts/jobfeed/`, or the
daily run keeps executing the old copy.

Then create a scheduled task (Claude Code's `/schedule`, or a scheduled task
in the desktop app) for early each morning. Its prompt is the block under
**Prompt** in [scripts/jobfeed/ROUTINE.md](../scripts/jobfeed/ROUTINE.md),
with your Desk URL pasted over `$DESK_ARTIFACT_URL`. Run it once by hand and
check that the **Today** view fills in.

## 5. Optional extras

- **Job export.** If you have a read-only listings export (format in
  `scripts/jobfeed/sources.py`), store `{"jobExport": {"url": "..."}}` in
  `secrets/export`; locally, `JOBFEED_EXPORT_URL` overrides it. The ranker
  works without it.
- **Warm paths.** `python3 scripts/warm_paths.py` joins your LinkedIn
  `Connections.csv` (exported by you into `applications/private/`) to your
  open roles. ArtifactData `set` `secrets/warm` with the output file and the
  Desk shows "Warm path: N people you know" on matching roles.
- **Import.** The **Tune** view imports a CSV or a Resume Studio
  `library.json`, if you were tracking applications elsewhere.

## Keeping the Desk and tracker.csv in step

`tracker.csv` is the ledger; the Desk's `apps` collection is a projection of
it. Two scripts move changes across, and neither ever overwrites a change the
other side made since the last sync:

| Direction | Script | When |
|---|---|---|
| tracker.csv → Desk | `scripts/desk_sync.py build` | after `/apply`, `/outcome`, `/outlook-sync` or anything that writes tracker rows |
| Desk → tracker.csv | `scripts/desk_to_tracker.py` | after you move cards or mark roles applied in the Desk |

Both read an `ArtifactData list apps` export first; their docstrings give the
exact steps. `/tailor` already runs the first one at the end.

## Changing the season

The page reads `SEASON` in `tracker/src/01-core.js`. The ranker has its own
copy of the season in three places, all in `scripts/jobfeed/`:

- `sources.py`: the two aggregator URLs name the season's repositories
  (`Summer2027-Internships`).
- `score.py`: `FUTURE_SUMMER`, `OFF_SEASON` and `PAST_TERM` match term names
  by year.
- `config.py`: `grad` and `grad_year` in `PROFILE`.

Change them together, run `test_jobfeed.py`, rebuild the page, and re-bundle
the ranker.

## Troubleshooting

- **Stuck on "Loading your internship desk…".** The capabilities weren't
  declared, or were declared on a different artifact. Ask Claude Code to
  read the declaration of the artifact in `DESK_ARTIFACT_URL`.
- **Today is empty.** No run has written `feed/<date>` yet. Check
  `runs/<date>` in the database: a failed run writes `{ok: false, error}`.
- **The run uses old ranking logic.** Re-bundle and set `code/jobfeed`.
- **`/tailor` finds nothing.** It only picks up requests in state `queued`.
  The contract is [docs/contracts/desk-requests.md](contracts/desk-requests.md).
