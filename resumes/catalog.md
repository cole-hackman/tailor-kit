# Resume catalog — Avery Quinn (fictional example)

Every fact a resume, cover letter or typed answer may state lives here, with
the source it came from. Avery Quinn, Example State University, Acme Logistics
and both projects are invented so the pipeline has something to run on.
Replace this file with your own catalog (SETUP.md, "Fill in your catalog").

Sources read for this catalog:
- `resumes/master/resume_swe.tex`, `resumes/master/resume_pm.tex`
- Avery's internship offer letter and end-of-internship review (Acme Logistics)
- The Budget Buddy and Trailhead Maps repositories

---

## 1. Rules

**Current masters.** Two one-page masters: `resumes/master/resume_swe.tex`
(SWE) and `resumes/master/resume_pm.tex` (PM). Their bullets are below under
`CUR-` IDs, tagged `[CURRENT MASTER: swe]`, `[CURRENT MASTER: pm]` or both.

### 1a. Bullet and layout rules

- One page. Re-check the page count after every edit
  (`python3 scripts/check-resume.py <file.tex>`).
- Dot bullets. Every bullet is one or two lines. A second line is never under
  59 characters or over 105.
- Action verb first. No semicolons inside a bullet.
- Present tense for ongoing work; past tense for completed work.
- Order inside a bullet: problem, then mechanism, then number.
- Source rule: variants draw from two sources: bullets tagged
  `[CURRENT MASTER]`, and facts tagged `[attestation: <name>, <date>]`. A
  variant may pull a `[BENCH]` bullet or attested fact the master omits when
  the posting asks for it, under the same bullet rules and the one-page check.
  Nothing enters a variant from outside this catalog.
- No invented numbers. A number on a page must appear in a master or in this
  catalog. If a bullet wants a metric and none is recorded, it stays
  qualitative.
- Titles, dates, employers and numbers never move between entries. A tool
  stays on the entry it was used on.
- Don't restructure sections or change the macros.

### 1b. Landmines

- One extra wrapped line can push Skills to page 2.
- `audit.py` NEW WORDS lines flag wording found in neither a master nor this
  catalog. Read them by hand.

### 1d. Acme Logistics → Constraints

From the end-of-internship review [attestation: Avery Quinn, 2026-09-15]:
- ❌ Production: the email parser ran in staging and a two-week pilot with
  one dispatch team. Never "shipped to production" or "used by customers".
- ❌ Leadership: Avery worked under a mentor on a team of six. Never "led" or
  "managed".
- ✅ The 1.8 s → 420 ms latency figure was measured on the staging copy only;
  say so when it appears in prose.

---

## 2. Header and education

### Contact

- Name: Avery Quinn
- Phone: 555-0142
- Email: avery.quinn@example.com
- Location line: Portland, OR
- Site: example.com/avery · LinkedIn: linkedin.com/in/example-avery-quinn · GitHub: github.com/example-avery-quinn

### Education

- Example State University · Portland, OR
- Bachelor of Science in Computer Science, Sep. 2023 -- Jun. 2027
- GPA: **3.71** [attestation: Avery Quinn, 2026-09-01]

- CUR-E-01 `GPA: 3.71. Coursework: Data Structures, Databases, Operating Systems, Software Engineering.` [CURRENT MASTER: swe, pm]

---

## 3. Roles

### 3.1 Acme Logistics — Software Engineering Intern

- Company line: `Acme Logistics` · Portland, OR · Jun. 2026 -- Sep. 2026
- Title: "Software Engineering Intern" on every variant (the offer letter's title) [attestation: Avery Quinn, 2026-09-15]
- Stack: Python, PostgreSQL, pytest, GitHub Actions.
- Interviewed 9 dispatchers in the first two weeks before choosing what to build [attestation: Avery Quinn, 2026-09-15]
- The parser covered 4 of the team's 6 carriers by the end of the internship; the other 2 sent PDFs only [attestation: Avery Quinn, 2026-09-15]

- CUR-AL-01 `Found that dispatchers re-entered every delivery exception by hand, then built a Python service that parsed carrier status emails into tickets, cutting manual entry for 4 of 6 carriers.` [CURRENT MASTER: swe, pm]
- CUR-AL-02 `Added a PostgreSQL index and query rewrite to the shipment search API after profiling slow requests, bringing p95 latency from 1.8 s to 420 ms on a full-size staging copy of the shipment dataset.` [CURRENT MASTER: swe, pm]
- CUR-AL-03 `Wrote 140 pytest cases around the parser and set them to run in GitHub Actions on every pull request, so carrier format changes failed in CI instead of surfacing as missing tickets in dispatch.` [CURRENT MASTER: swe]
- CUR-AL-04 `Interviewed 9 dispatchers before writing any code, ranked their pain points by hours lost per week, and used the ranking to pick email parsing as the first build over a new dashboard.` [CURRENT MASTER: pm]
- BENCH-AL-01 `Presented the parser pilot to the operations lead at the end of the internship, with a written handoff the team used to plan support for the two PDF-only carriers.` [BENCH] [attestation: Avery Quinn, 2026-09-15]

### 3.2 Example State University Library — Student Web Developer

- Company line: `Example State University Library` · Portland, OR · Jan. 2025 -- Present
- Stack: React, Django.

- CUR-LIB-01 `Rebuilt the study-room booking page in React with keyboard navigation and screen-reader labels, after an accessibility review flagged the old form as unusable for anyone navigating without a mouse or with a screen reader.` [CURRENT MASTER: swe, pm]
- CUR-LIB-02 `Maintain the library's Django site with one other student developer, shipping fixes from a shared issue queue that the reference desk staff use to report broken pages, links, and forms.` [CURRENT MASTER: swe, pm]

---

## 4. Projects

### 4.1 Budget Buddy

- Heading: `Budget Buddy` · TypeScript, Next.js, SQLite · Feb. 2025 -- Present
- 35 weekly users, all classmates, counted from login records [attestation: Avery Quinn, 2026-09-01]

- CUR-BB-01 `Built a budgeting web app that imports bank CSV exports and sorts transactions into categories with user-editable rules, used weekly by 35 classmates to track rent, groceries, and shared bills.` [CURRENT MASTER: swe, pm]
- CUR-BB-02 `Wrote the rule engine as a pure TypeScript module with Vitest tests so new import formats could be added without touching the UI, and each format arrived with its own fixture file and test cases.` [CURRENT MASTER: swe, pm]

### 4.2 Trailhead Maps

- Heading: `Trailhead Maps` · Python, FastAPI, Leaflet · Sep. 2024 -- Dec. 2024

- CUR-TM-01 `Built a map of 120 local trailheads with parking and accessibility notes, pulling public park data into a FastAPI backend and a Leaflet front end that works on phones at the trailhead.` [CURRENT MASTER: swe, pm]
- BENCH-TM-02 `Added offline map tiles so the map loads with no signal at remote trailheads.` [BENCH] [draft: not yet confirmed]
- BENCH-TM-01 `Cached park data nightly in SQLite so the map kept working through a weekend outage of the public data portal, and showed each visitor when every trailhead note was last refreshed.` [BENCH] [attestation: Avery Quinn, 2026-09-01]

---

## 5. Skills → evidence

| Skill | Evidence |
|---|---|
| Python | Acme Logistics (parser service), Trailhead Maps (FastAPI) |
| TypeScript / JavaScript | Budget Buddy, Library (React) |
| SQL | Acme Logistics (PostgreSQL), Budget Buddy (SQLite) |
| Java | coursework: Data Structures [attestation: Avery Quinn, 2026-09-01]; no repo |
| React, Next.js | Library booking page, Budget Buddy |
| Django | Library site |
| FastAPI | Trailhead Maps |
| PostgreSQL, SQLite | Acme Logistics, Budget Buddy, Trailhead Maps |
| Git, GitHub Actions | Acme Logistics (CI on every pull request) |
| pytest, Vitest | Acme Logistics, Budget Buddy |
| Docker | listed only: local Postgres for Acme development [attestation: Avery Quinn, 2026-09-15] |
| Leaflet | Trailhead Maps |
| user interviews, requirements docs | Acme Logistics (9 dispatcher interviews) |
| Figma | listed only: Budget Buddy mockups [attestation: Avery Quinn, 2026-09-01] |
| SQL analysis | Acme Logistics (ranked pain points from ticket data) |

---

## 6. Needs my input

### 6a. Conflicts between sources

1. OPEN — The pilot team count: the review says "one dispatch team", Avery's notes say "the north-side team and part of the airport team". Until resolved, say "one dispatch team" only.

---

## 7. Interview stories

### STORY-email-parser

Situation: dispatchers re-typed every delivery exception. Task: cut the
manual entry. Action: interviewed 9 dispatchers (CUR-AL-04), built the parser
(CUR-AL-01), guarded it with CI tests (CUR-AL-03). Result: 4 of 6 carriers
covered; the 2 PDF-only carriers handed off (BENCH-AL-01).
