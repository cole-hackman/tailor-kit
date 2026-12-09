<h1 align="center">tailor-kit</h1>

<h3 align="center">Tailor a one-page LaTeX resume to every posting, without inventing a thing</h3>

<p align="center">
  Most resume tailoring tools rewrite your bullets until they match the posting.<br>
  tailor-kit rewrites them only from facts you wrote down first, and checks every number.
</p>

<p align="center">
  <a href="SETUP.md">🚀 Set up</a> ·
  <a href="AGENTS.md">🤖 Rules for agents</a> ·
  <a href="#-commands">🧰 Commands</a>
</p>

---

### Menu

- [Features](#-features)
- [The problem](#-the-problem)
- [How the pipeline flows](#-how-the-pipeline-flows)
- [Quick start](#-quick-start)
- [Commands](#-commands)
- [Scripts](#-scripts)
- [Layout](#-layout)
- [Optional extras](#-optional-extras)
- [Known limitations](#-known-limitations)

---

## ✨ Features

- **A catalog is the only source.** Every bullet, number and skill on a page traces to `resumes/catalog.md`, where you record each fact once with where it came from.
- **No invented numbers.** `audit.py` fails a variant that carries a number found in neither a master nor the catalog. `verify-answers.py` does the same for cover letters and typed answers, sentence by sentence, against the IDs each sentence cites.
- **One page, every time.** `check-resume.py` compiles with tectonic, fails on anything but one page, and flags bullets whose second line is too short or too long.
- **A copy-paste .txt that matches the PDF.** `tex2txt.py` builds the plain text for application forms and fails unless every line appears in the PDF in reading order.
- **One folder per application.** Resume PDF, .tex, .txt, posting and cover letter filed together, moved through four stage folders as the application moves.
- **An append-only tracker** (`applications/tracker.csv`), written only through `tracker_append.py`, under a lock.
- **Claude Code workflows** (`/apply`, `/tailor-new`, `/fill`, `/outcome`, `/outlook-sync`, `/rank`, `/scrape`) that run the pipeline with these checks built in.
- **A worked example.** A fictional candidate, Avery Quinn, ships with the repo so `make example` runs the whole pipeline before you add anything of your own.

---

## 🧩 The problem

Tailoring a resume per posting is where people (and models) start making
things up: a metric gets rounded up, a tool moves from one job to another, a
job title turns into the posting's title. Each change looks harmless and the
total is a resume you can't defend in an interview.

tailor-kit splits the work in two. You write the facts once, with sources,
in a catalog. Tailoring then rewrites, reorders and trims freely, but a set of
scripts refuses anything the catalog doesn't hold.

---

## 🔧 How the pipeline flows

```mermaid
flowchart LR
    P[Posting<br/>jobs/] --> V[variant-plan<br/>coverage + wording plan]
    C[(catalog.md<br/>facts + sources)] --> V
    M[Two masters<br/>SWE, PM] --> V
    V --> T[Variant .tex<br/>resumes/tailored/]
    T --> K[check-resume<br/>one page]
    K --> F[Role folder<br/>PDF, .tex, .txt, posting]
    F --> A[audit<br/>numbers, skills, titles]
    A --> R[tracker.csv]
    R --> FILL[/fill: you review<br/>and click Submit/]
```

1. **Save the posting** to `jobs/` from the employer's own careers page.
2. **Plan the variant** with the `variant-plan` skill: eligibility check, a
   coverage table of the posting's requirements against catalog IDs, a reorder
   and trim plan, and every wording change with the ID it comes from.
3. **Copy the matching master** (SWE or PM) and make only the planned changes.
4. **Check the layout** with `check-resume.py`.
5. **File it** in `1 Pending Submission/<Company>/<Role>/` with the PDF, .tex,
   .txt and the posting, then run `audit.py`.
6. **Track it** with `tracker_append.py`, then apply, and record outcomes with
   `/outcome` or from mail with `/outlook-sync`.

`/apply` runs steps 1–6 for one posting; `/tailor-new` runs them for every
posting in `0 Pending Customization`.

---

## 🚀 Quick start

Requirements: [tectonic](https://tectonic-typesetting.github.io/), Python 3.10+
with `pypdf`, and [Claude Code](https://claude.com/claude-code) for the
workflows. Node 18+ only for the optional Electron app.

```bash
git clone <this repo> tailor-kit
```

```bash
cd tailor-kit
```

```bash
python3 -m pip install pypdf
```

```bash
make check
```

```bash
make example
```

`make check` runs every test. `make example` compiles the fictional
candidate's example variant, files it in
`1 Pending Submission/Example Co/Software Engineer Intern/`, builds the .txt
and audits it; it should end with `AUDIT PASS`.

Then make it yours: [SETUP.md](SETUP.md) walks through the candidate config,
your masters, your catalog and your first variant.

---

## 🧰 Commands

Claude Code slash commands in `.claude/commands/`, plus the repo's own skills
in `.claude/skills/`.

| Command | What it does |
|---|---|
| `/apply <posting>` | Tailor one variant for one posting, file the role folder, audit it, add the tracker row |
| `/tailor-new` | Run `/apply` for every untailored posting in `0 Pending Customization`, and draft answers to any application questions |
| `/tailor` | Same, for roles queued from an optional Desk artifact (`DESK_ARTIFACT_URL`) |
| `/fill <company>` | Fill one application form in your browser from the packet and `answers.md`, then stop. You review and click Submit |
| `/outcome <company> <status>` | Record a status change (applied, oa, interview, rejected, offer) |
| `/outlook-sync` | Read job mail through Microsoft Graph (read-only) and update the tracker |
| `/rank` | Score saved postings against the catalog and write `jobs/shortlist.md` |
| `/scrape` | Pull new postings from community internship-board READMEs into `jobs/inbox/` |

| Skill | What it does |
|---|---|
| `variant-plan` | Plans one variant: eligibility, coverage table, reorder and trim, every wording change with its catalog ID. Proposals only |
| `answer-draft` | Drafts free-response answers and cover letters for their reader, every fact cited, then runs `verify-answers.py` until it passes |
| `prep` | Interview or online-assessment practice bound to the catalog; flags any claim past it |

---

## 📜 Scripts

| Script | Use |
|---|---|
| `check-resume.py <file.tex>` | Compile; fail on anything but one page; print every bullet's second-line length |
| `tex2txt.py <file.tex> <out.txt> <compiled.pdf>` | Build the copy-paste .txt; fail unless every line is in the PDF in order |
| `audit.py <slug> "<role folder>" "<Company>" "<Role>"` | Re-run the check and verify the role folder, numbers, skills, titles and dates; print NEW WORDS for a human to read |
| `verify-answers.py --text <file>` | Check a cited cover letter or answer file sentence by sentence |
| `cover_letter.py <body.txt> "<role folder>" --address "A\|B\|C"` | Typeset a cover letter from the template; fail on anything but one page |
| `tracker_append.py new\|carry\|show ...` | The only way anything writes `applications/tracker.csv` |
| `catalog_ids.py [--eligible]` | List every citable catalog ID and whether it may be used |
| `packet.py`, `answers.py`, `preflight.py` | Build and check the `/fill` packet for one application |
| `mailsync.py`, `mailcode.py` | Read job mail and verification codes through Microsoft Graph (Mail.Read) |
| `simplify-profile.py swe\|pm` | Build a plain-text profile for form autofill tools from a master |

`make check` runs every `scripts/test_*.py`.

---

## 🗂 Layout

| Path | What it holds |
|---|---|
| `config/candidate.json` | Your name, file prefix, contact line, master paths, bounds on claims |
| `resumes/master/` | Your two masters, SWE and PM |
| `resumes/catalog.md` | Every fact, with its source and ID |
| `resumes/tailored/` | One `.tex` per posting: `<track>-<company>-<role>.tex` |
| `resumes/cover-letter/template.tex` | Cover-letter layout |
| `answers.md` | Form answers for `/fill` |
| `jobs/` | Saved postings |
| `applications/tracker.csv` | The ledger |
| `0 Pending Customization` … `3 Archived` | Role folders by stage (git-ignored) |
| `apply/` | Form-fill adapters for Greenhouse, Lever and Ashby |
| `app/` | An older Electron resume editor and Chrome capture extension (optional) |
| `tracker/` | Source for the optional Desk artifact |
| `docs/` | Contracts, setup notes, third-party notices |

---

## ➕ Optional extras

**Third-party skills.** The workflows don't need them, and several score
"match percentages" and keyword counts the pipeline ignores on purpose. If you
want them anyway, they come from
[Paramchoudhary/ResumeSkills](https://github.com/Paramchoudhary/ResumeSkills)
(install them with the method that repo describes):
academic-cv-builder, application-form-filler, career-changer-translator,
cold-email-writer, cover-letter-generator, creative-portfolio-resume,
executive-resume-writer, interview-prep-generator, job-description-analyzer,
linkedin-profile-optimizer, offer-comparison-analyzer,
portfolio-case-study-writer, reference-list-builder, resume-ats-optimizer,
resume-bullet-writer, resume-formatter, resume-quantifier,
resume-section-builder, resume-tailor, resume-version-manager,
salary-negotiation-prep, tech-resume-optimizer.

**Outlook mail.** `/outlook-sync` and verification codes for `/fill` need a
Microsoft Entra app registration with delegated Mail.Read. Steps in
[docs/mailcode-setup.md](docs/mailcode-setup.md); variables in `.env.example`.

**The Desk.** A claude.ai artifact that tracks applications, ranks new
postings each morning and queues roles for `/tailor`. Setup in
[docs/desk-setup.md](docs/desk-setup.md); source in `tracker/`. Claude only:
with Codex or another agent, skip it and use `/tailor-new`.

**The Electron app.** `cd app && npm install && npm run dev`. A LaTeX editor
with a PDF preview and a job-capture Chrome extension (`app/extension/`). It
predates the catalog pipeline and doesn't read the catalog.

---

## 🚧 Known limitations

- The audit's number check matches strings: a number that already exists
  anywhere in a master or the catalog passes, even if it moved to the wrong
  entry. Read the variant against the plan.
- NEW WORDS lines are information, not failures. A model asked to "mirror the
  posting" will add claims there; read them.
- `/fill` adapters cover Greenhouse, Lever and Ashby. Workday and iCIMS are
  filled by hand.
- There's no slack on a one-page resume: one extra wrapped line can push the
  Skills block to page 2. Re-run `check-resume.py` after every edit.
- The cover letter and resume templates assume US letter paper.

---

## 📄 License

[MIT](LICENSE). Pieces ported from other MIT-licensed projects carry their notices in
[docs/third-party/](docs/third-party/).
