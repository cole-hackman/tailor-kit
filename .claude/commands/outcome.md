# /outcome — Record a status change on an application

`$ARGUMENTS`: `<company> [role words] <status> [note]`, e.g.
`/outcome databricks applied` or `/outcome coinbase hr interview phone screen 10/2`.
Status is one of: `applied`, `oa`, `oa_submitted`, `interview`, `offer`, `rejected`, `withdrawn`.

`applications/tracker.csv` is **append-only**. Every change adds one full row.
The current state of an application is its **last** row for that
company + role. Never edit or delete an existing row.

Columns: `company,role,track,posting_path,date_posted,applied_date,applied_at,resume_variant,status,last_update,source,referral,notes`

- `date_posted`: the day the posting went live, `YYYY-MM-DD`, or the age
  string `/scrape` records (`3d before 2026-09-30`). Empty when unknown.
- `applied_date`: the submission day, `YYYY-MM-DD`. `applied_at`: the same
  moment with local time, `YYYY-MM-DDTHH:MM`. Both empty until `applied`.
- `source`: where the posting was found, one short token such as
  `board:SimplifyJobs`, `linkedin`, `company-site`, `handshake`, `referral`.
- `referral`: empty when none; otherwise `yes` or `yes: <who, by role>`.

Older rows may have these four fields empty. Never backfill them from
memory; fill one only from the posting, a board frontmatter, or the user.

Status vocabulary: `pending` (seeded, not yet sent) → `applied` → `oa` →
`oa_submitted` (you finished the test, no word back yet) → `interview` → `offer`, plus `rejected` and `withdrawn`. `rejected` and
`withdrawn` are final. Every other status is open.

---

## Step 1: Find the application

Read `applications/tracker.csv` with Python's `csv` module (roles and paths
contain commas and spaces; never split on commas by hand). Collapse it to the
last row per (company, role). Match company case-insensitively, then narrow by
any role words.

- One match → go on.
- Several matches (e.g. two Coinbase roles) → list them and ask which one.
- No match → ask the user for company, role, track, posting path, and, if they
  know them, `date_posted` and `source`, and use them for a new row. Don't
  guess; leave unknown fields empty.

If the status isn't in the vocabulary, or the current status is already final,
say so and stop.

## Step 2: Move the folder (only when the new status is `applied`)

Three folders, by stage: `0 Pending Customization/`
(postings not yet tailored), `1 Pending Submission/<Company>/<Role>/` (the
tailored PDF, .tex, .txt and posting, waiting for you to submit) and
`2 Submitted/<Company>/<Role>/` (submitted).

- If the current `posting_path` starts with `1 Pending Submission/`: move the
  whole role folder to `2 Submitted/<Company>/<Role>/` with a plain `mv`
  (these folders are not tracked by git). Refuse if that folder already
  exists. Remove the now-empty `1 Pending Submission/<Company>/` folder if
  nothing else is in it. A `.DS_Store` alone counts as empty: delete it and the folder.
- If it starts with `0 Pending Customization/` (submitted without a
  variant): move the file to `2 Submitted/<Company>/`.
- The new row's `posting_path` is the new location.

Postings anywhere else (e.g. `jobs/`) stay where they are. Never move
anything for any other status.

## Step 3: Append the row

Copy company, role, track, resume_variant, date_posted, source and referral
from the current row. Then set:

- `posting_path`: from Step 2, or unchanged
- `applied_date` and `applied_at`: when the new status is `applied`, today
  and now (`YYYY-MM-DD`, `YYYY-MM-DDTHH:MM` local). If the user gives the real
  submission date or time, use that instead. Otherwise carry both values.
- `date_posted`, `source`, `referral`: carry the current values, unless
  the user states one in the note (e.g. `/outcome rundoo applied referral: a
  university alum on the product team`), in which case set it.
- `status`: the new status
- `last_update`: today (YYYY-MM-DD)
- `notes`: the user's note, or the source (e.g. `outlook-sync: "<subject>"
  <date>`). No line breaks.

Write it with the locked helper, never by hand. It carries every other field from
the current row:

```bash
python3 scripts/tracker_append.py carry "<company>" "<role>" status=<status> \
  posting_path="<path>" notes="<note>"
```

For `oa`, also record the invite:

```bash
python3 scripts/assessments.py add "<company>" "<role>" platform="<platform>" \
  received=<date> source="<sender, date, subject>"
```

Add `due=` and `time_limit=` only if the invite states them. Never estimate either.
When the user finishes one, run `python3 scripts/assessments.py update "<company>"
"<role>" status=submitted`.

## Step 4: Confirm

Print the application's row history (all its rows, oldest first) and the
file move, if one happened. For `offer`, say that accepting or declining is
the user's decision. This command never infers it.
