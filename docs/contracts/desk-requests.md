# Desk requests contract (desk-requests/1)

How the Desk artifact asks the local runner on your computer to do work, and
how the runner reports back. Today the only kind is `tailor`. Optional: only
`/tailor` uses it; `/tailor-new` needs no Desk.

## Where

Artifact database of your Desk artifact (its URL in `.env` as
`DESK_ARTIFACT_URL`), collection `requests`.
Access rule: read owner, write owner. Only you create requests and only
your own Claude Code session (the runner) updates them.

## Document

`requests/<id>`, where `<id>` is `q` + the pick's job id when the request
comes from a daily pick, otherwise `q` + the Desk app id. One request per
role; clicking Tailor again on a finished or failed request overwrites it
with a fresh `queued` one.

| Field | Written by | Meaning |
|---|---|---|
| `contract` | Desk | `"desk-requests/1"` |
| `kind` | Desk | `"tailor"` |
| `jobId`, `appId` | Desk | feed job id and/or Desk app id (either may be empty) |
| `company`, `title`, `url`, `ats`, `location`, `family`, `resume`, `pay` | Desk | copied from the pick or app; `url` is the posting URL; `resume` is the master the feed recommends |
| `state` | both | see below |
| `requestedAt` | Desk | epoch ms |
| `claimedAt`, `updatedAt`, `finishedAt` | runner | epoch ms |
| `log` | runner | list of `{at, text}`, newest last, at most 30 |
| `result` | runner | set when finished, see below |
| `error` | runner | one sentence when `blocked` or `failed` |

### States

`queued` (Desk) → `claimed` → `posting` → `planning` → `compiling` →
`filing` (runner) → one of:

- `ready`: every gate passed (below). You review the PDF and submit.
- `needs_review`: the files exist, but something needs your eyes (NEW WORDS
  lines, unsupported requirements, ask fields, a fix the runner could not
  make). Nothing is wrong with the facts as far as the checks can tell.
- `blocked`: nothing was filed. variant-plan said BLOCKED or UNKNOWN
  (eligibility), or the posting could not be read from the employer's site.
- `failed`: a tool broke. `error` says where; partial files are listed in
  `result.files` if any.

The Desk may delete a request only while it is `queued` (Cancel).

### `result`

```
{ slug, master, folder, track, files: [..], posting,
  checks: { checkResume, tex2txt, audit },   // "pass" | "fail" | "skipped"
  newWords: [..], unsupported: [..], domainMatch: [..],
  reordered: [..], reworded: [..], catalogIds: [..],
  packet: "none" | "ready" | "asks", asks: [..] }
```

## Ready gate

`ready` only if all hold: check-resume `OK` (one page, no SHORT/LONG lines),
tex2txt `OK`, `AUDIT PASS`, variant-plan not BLOCKED, no tool, product or platform name in NEW WORDS
(ordinary wording is reported, not gated), an empty `Needs you` list, no
unsupported requirement,
and `resumes/master/` plus `resumes/catalog.md` hash the same before and
after the run. Anything else that still produced a filed variant is
`needs_review`.

## Never

The runner never opens an application form, never submits, never enters
personal details anywhere, and never edits a master or catalog.md.
Submission stays yours: `/fill` fills, you review and click Submit.
