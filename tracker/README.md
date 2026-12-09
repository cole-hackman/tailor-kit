# Internship Desk (artifact)

Source for the claude.ai artifact: an internship tracker and daily ranked
feed for one season (`SEASON` in `src/01-core.js`). Setup, from build to the
daily run: [docs/desk-setup.md](../docs/desk-setup.md). The published
artifact's URL is not stored in the repo; scripts and the daily routine read
it from the `DESK_ARTIFACT_URL` environment variable.

```bash
tracker/build.sh   # src/* → internship-desk.html (the published file, git-ignored)
```

React 18 + htm from the CDN, no build tooling. `src/` is concatenated in
order: `head.html`, `styles.css`, then `01-core.js` … `05-tune.js`.

## Views
- **Today**: the morning's ranked picks with a score breakdown, reasons and
  flags, resume recommendation, and Apply / Save / Star / Skip-with-reason.
  Also the next 75 roles and a market pulse.
- **Pipeline**: board (drag between stages) and sortable table. The detail
  drawer has a stage stepper, timeline, interviews, contacts, next step,
  and Claude-drafted follow-ups, prep briefs and thank-you notes.
- **Agenda**: weekly goal and streak, upcoming interviews and deadlines,
  follow-ups due, roles to apply to next, and applications gone quiet.
- **Outcomes**: funnel, weekly volume against the goal, where everything
  stands, and response and interview rates by role family, resume, source,
  referral, pick score and company tier. Plus a Claude weekly review.
- **Tune**: ranking preferences (read by the daily run), import from
  Resume Studio `library.json` or CSV, and CSV/JSON export.

## Database (artifact `db`)
Declared by `capabilities.json` (db with its access rules, plus `sample`,
`user` and `downloads`).

| path | written by | shape |
|---|---|---|
| `apps/<id>` | page | application: status, furthest, events[], interviews[], contacts[], … |
| `triage/<jobId>` | page | `{action: skip|star, reason, company, title, family, locations, at}` |
| `config/prefs` | page / seed | ranking + tracker preferences (`scripts/jobfeed/config.py` DEFAULT_PREFS) |
| `config/profile` | seed | `{summary}` used to ground the Claude helpers |
| `feed/<date>` | daily run | `{picks[], more[], pulse, alerts[], stats, weights}` |
| `state/index`, `state/seen` | daily run | feed dates; first-seen date per pick |
| `runs/<date>` | daily run | run stats or `{ok: false, error}` |
| `code/jobfeed` | owner only (db rule) | the ranker bundle the daily run executes; see `scripts/jobfeed/ROUTINE.md` |
