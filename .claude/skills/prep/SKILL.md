---
name: prep
description: Interview or online-assessment practice for one application, bound to resumes/catalog.md. Runs a mock one question at a time, a prep plan, or a post-interview debrief, and flags any claim past the catalog. Use for "/prep", "mock", "practice", "debrief", and before an interview or one-way video.
---

# /prep

`$ARGUMENTS`: `<company> [role words] [mock|plan|debrief]`. Default is `mock`.

Facts come from the catalog, not a CV file.

## Read first

1. `CLAUDE.md`, and STATE.md decisions and landmines if present.
2. `resumes/catalog.md` §1d (claim bounds), §1e, §1f, and §7 stories.
3. The role folder: posting, `<prefix>_Resume.txt`, any `Application_Answers.md`.
4. `notes/<company>-*prep*.md` if one exists.
5. `applications/assessments.csv` for an OA row. Platform, due date and rules come
   only from the invite. If they're blank, say so and ask.

## Check the employer's AI policy first

Search the employer's own site for an AI-use or candidate policy before anything
else, and quote what it says about interview prep. If it bars AI-generated scripts
or AI help, this skill gives facts and practice only, and no
written answers. **Never write the user an answer to memorize, for any employer.** Point
at what's missing and have them say it again. Nothing here runs during a real
interview or assessment.

## Modes

**mock:** One question at a time, with no hints, and wait for the answer. Questions
come from the posting and the filed resume, and are labelled as guesses unless a
source says otherwise. For one-way video, use the time limit from the invite when
there is one. After each answer give:

- **What landed:** specific to what they said.
- **What to sharpen:** one or two items.
- **What's missing:** the point, not replacement wording.
- **Status:** Strong, Solid or Gap.

**plan:** Competencies from the posting, the catalog IDs behind each, honest gaps,
and what they must answer themselves. No scripts.

**debrief:** Ask what they asked. Record questions and any stated priorities in the
role's prep note. Add nothing to the catalog without the user's attestation.

## Every figure is checked

Before coaching on an answer, check each number, scope word and outcome against the
catalog. Then check it mechanically: cite the answer's sentences to catalog IDs in a
scratch file and run `python3 scripts/verify-answers.py --text <file> --accept-words
<their wording>`. Report one of five outcomes for each claim:

- `supported`: the cited entry states it.
- `contradicted`: the catalog states something else. Show both.
- `derived-unverified`: their arithmetic from catalog facts. Show the working.
- `no-record`: the catalog is silent. Ask where it comes from, without leading them.
- `cannot-confirm`: they say they can't back it. It leaves their answers.

Never call a figure supported because it resembles one in a resume. Never suggest a
number. A claim they retract goes under "Retracted" in the role's prep note, and later
sessions treat it as off limits unless they restore it.

## Stories

New stories go in catalog §7 only after the user has read them, and they add no fact. Story
IDs aren't citable: cite the underlying IDs.

## End of session

Summarize Strong, Solid and Gap by competency, and list every overclaim. Save a
verbatim transcript with competency tags to `notes/prep/<company>-<date>.md`. Skip
comp floors and hiring-manager negotiation coaching: these are intern rounds.
