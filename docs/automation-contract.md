# Automation pipeline: shared contract

Written so the form-filling pieces can be built in
parallel. Every script and adapter below reads or writes these shapes. If a
piece needs a field that isn't here, add it here in the same change.

## Hard limits

- CAPTCHAs, creating ATS accounts, typing passwords, and anything needing
  your real credentials stay with you. Code pauses and reports; it never
  works around them.
- Nothing reads your inbox in a browser. Verification codes come only
  through `scripts/mailcode.py` (Graph), which outputs the code and nothing else.
  /outlook-sync reads mail only through `scripts/mailsync.py` (same sign-in,
  Mail.Read), which prints job-related mail to stdout and writes nothing.
- **No code anywhere clicks, focuses, or submits a form's Submit control.**
  You click Submit yourself after reviewing the filled form; `/fill` stops at
  the review summary. Adapters and harnesses have no submit path at all.
- Every claim in a free-response answer traces to a catalog.md ID under the
  no-invented-numbers rule.
- LinkedIn Easy Apply is out of scope.
- Live-form tests use the fake fixture identity below, never your real data,
  and never click Submit.

## Fake fixture identity (for live-form tests only)

```
first_name Testy · last_name Fixture · email fixture.test@example.com
phone 555-0100 · linkedin https://www.linkedin.com/in/example
```

## answers.md tags (step 2)

Each assignment line may carry trailing tags after the source comment:

```python
legally_authorized = "Yes"     # you fill in · confidence: ask · aliases: authorized to work, work authorization
```

- `confidence: exact` = safe to fill without asking. `confidence: ask` = never
  filled; listed as ASK in the packet. A line with no tag is `exact` only if
  its source comment cites a master or catalog.md and does not say "you fill
  in"; otherwise `ask`.
- `aliases:` comma-separated lowercase phrases matched against form labels.

`scripts/answers.py` API (importable; `sys.path` insert of `scripts/`):

```python
load_answers(path="answers.md") -> dict[str, dict]
# {"email": {"value": "avery.quinn@example.com", "confidence": "exact",
#            "aliases": ["email address"], "source": "masters, header; catalog.md:191",
#            "section": "Identity and contact", "question": "Email address. ..."}}
match_label(label: str, answers: dict) -> str | None   # best key for a form label, or None
```

CLI: `python3 scripts/answers.py` prints a table; `--json` dumps the dict;
`--asks` lists every ask key.

## Role folder

`1 Pending Submission/<Company>/<Role>/` holds `<prefix>_Resume.pdf`,
`<prefix>_Resume.tex`, `<prefix>_Resume.txt`, the posting `.md`, and
after this pipeline: `packet.json`, `packet.md`, `fill-dump.json`,
`fill-*.png`.

## applications/apply-urls.json (step 1, written by scripts/ats.py)

```json
{"1Password/Product Management Intern, End User Experience": {
   "company": "1Password", "role": "Product Management Intern, End User Experience",
   "ats": "ashby", "board": "1password", "job_id": "bef2e88e-...",
   "apply_url": "https://jobs.ashbyhq.com/1password/bef2e88e-.../application",
   "posting_url": "https://jobs.ashbyhq.com/1password/bef2e88e-...",
   "status": "resolved" | "unresolved" | "closed" | "unsupported",
   "evidence": "matched title 'Product Management Intern, End User Experience' on Ashby board 1password",
   "checked": "2026-10-29"}}
```

Keys are `<Company>/<Role>` folder paths relative to the stage folder.
`unsupported` = the ATS is Workday/iCIMS/Oracle/etc. (Simplify + you, by hand).

## packet.json (step 3 writes, steps 4–6 read and update)

```json
{
  "company": "1Password", "role": "Product Management Intern, End User Experience",
  "role_folder": "1 Pending Submission/1Password/Product Management Intern, End User Experience",
  "track": "pm", "ats": "ashby", "apply_url": "https://...",
  "resume_pdf": "<role_folder>/<prefix>_Resume.pdf",
  "submit": "user",                   // you always click Submit yourself
  "state": "drafted",                 // drafted → verified → filled → submitted
  "schema_source": "ashby-graphql" | "greenhouse-api" | "lever-html" | "dom-scan",
  "fields": [
    {
      "id": "_systemfield_email",     // the ATS's own field name/path; equals the DOM input's id or name
      "label": "Email", "type": "email",
      // type ∈ text textarea email phone url number select combobox yesno radio checkbox multicheck date file location
      "required": true,
      "options": [],                  // option labels for select/combobox/radio/multicheck/yesno
      "answer_key": "email",          // answers.md key, or null
      "status": "mapped",             // mapped | ask | free_response | file | eligibility | skip
      "value": "avery.quinn@example.com",   // what the adapter fills; null = leave alone
      "draft": null,                  // free_response only: text with [CATALOG-ID] citations
      "cited_ids": [],                // free_response only
      "note": ""                      // why it's ask/eligibility/skip
    }
  ],
  "verify": null,                     // step 4 writes {"result": "PASS"|"FAIL", "at": "...", "report": "..."}
  "fill": null                        // step 6 writes {"at": "...", "dump_hash": "sha256...", "mismatches": [...]}
}
```

Rules:
- The adapter fills only fields whose `value` is not null and whose status is
  `mapped`, `free_response` (only after `verify.result == "PASS"`), or `file`
  (file goes in by `file_upload`/`set_input_files`, never by the adapter's
  value path). `ask`, `eligibility` and `skip` are never filled.
- `free_response` `value` stays null until `scripts/verify-answers.py` passes;
  on PASS it sets `value` to the draft with the `[ID]` citations stripped.

## Adapter interface (step 5, `apply/adapters/*.js`)

Each file is plain browser JS with no imports, safe to paste into
`javascript_tool` or `page.evaluate`. `common.js` defines `window.__ccApply`
helpers; each ATS file registers itself:

```js
window.__ccApply.adapters.ashby = {
  match: (location) => /jobs\.ashbyhq\.com$/.test(location.hostname),
  scan: () => [/* fields in the packet.json field shape, value = current value */],
  fill: async (packet) => ({filled: [...ids], skipped: [...], errors: [{id, error}]}),
  dump: () => [/* {id, label, type, required, value} read back from the DOM */],
};
window.__ccApply.run = async (packet) => ({adapter, fill: ..., dump: ...});
```

`scripts/build-adapter.py <ats>` (or the harness) concatenates
`common.js + <ats>.js` into one string to inject. No adapter queries, clicks,
focuses or dispatches events on any submit button, and the harness asserts
that by grepping the adapter source for `submit` outside comments.
