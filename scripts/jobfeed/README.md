# jobfeed: daily internship ranker

Pulls every open Summer 2027 internship, reads the job descriptions it can,
and ranks them for you. The **Internship Desk** artifact
(`tracker/`) shows the result; `ROUTINE.md` is the daily job that connects
the two.

```bash
python3 scripts/jobfeed/run.py --out /tmp/out            # rank with defaults
python3 scripts/jobfeed/run.py --state export/ --out /tmp/out   # with tracker state
python3 -m unittest scripts/jobfeed/test_jobfeed.py      # offline tests
python3 scripts/jobfeed/enrich.py <posting url>          # inspect one JD's extracted signals
python3 scripts/jobfeed/bundle.py > bundle.json          # pack for the daily routine (see ROUTINE.md)
```

Standard library only; no installs.

## Pipeline

1. **Fetch** (`sources.py`): SimplifyJobs and vanshb03 `listings.json`
   (~20k rows) plus 86 company boards on Greenhouse, Ashby and Lever
   (`boards.json`). These catch postings before the aggregators do. Roles
   are merged by normalised company + title, so ids stay stable across days
   and sources.
2. **Filter** (`score.prefilter`): closed, older than `maxAgeDays`, past
   terms, senior/new-grad/PhD titles, families weighted 0, blocked companies
   or keywords, anything already tracked or skipped.
3. **Shortlist and enrich** (`enrich.py`): the best 160 by a first-pass
   score get their job description fetched from Greenhouse, Ashby, Lever or
   Workday (roughly two thirds of listings). That yields grad-year windows,
   clearance and citizenship requirements, degree level, pay, and skill
   overlap with the resumes.
4. **Score** (`score.py`): six weighted components (role 25, company 25,
   freshness 15, skills 15, location 10, term and eligibility 10), plus
   named bonuses and penalties. Every adjustment carries a label the page shows.
5. **Learn**: skips with a reason, stars, tracked applications and outcomes
   (response rate per role family once there are enough) adjust the next run.
6. **Select**: top `picksPerDay` with at most `perCompanyCap` per company,
   then the next `moreCount`.

## Tuning

Preferences live in the artifact (`Tune` view → `config/prefs`) and
override `config.DEFAULT_PREFS`. Edit `config.py` for things that change only
with the resumes: role-family patterns, company tiers, skills, warm ties.
Re-verify `boards.json` occasionally, because companies switch ATS.
