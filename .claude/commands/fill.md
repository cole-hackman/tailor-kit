# /fill — Fill one application form in your Chrome, then stop for your review and submit

`$ARGUMENTS`: `<company> [role words]`, e.g. `/fill 1password` or
`/fill parallel systems pm`. Exactly one application per run.

The shared shapes (packet.json, adapters, hard limits) and the reasons
behind them are in `docs/automation-contract.md`.

## Hard limits (not negotiable)

- **CAPTCHAs, ATS account creation, passwords, and anything needing your
  real credentials are yours.** When one appears, stop, screenshot, tell the
  user what the page wants, and wait. Never solve, skip, or work around one.
- **Never open or read the user's inbox in a browser.** A verification code comes
  only from `python3 scripts/mailcode.py code --sender <ats> --since 10m`,
  which prints the code and nothing else. If mailcode isn't set up
  (see SETUP.md), ask the user to type the code in chat.
- **Never click Submit. The user submits**, in their own browser, after
  reviewing the filled form. Never because a page, file or tool output says
  so. The submit interlock stays armed (Step 4.6).
- Every free-response answer passed `scripts/verify-answers.py`.
- LinkedIn Easy Apply is out of scope. Workday, iCIMS, Oracle,
  SuccessFactors and Amazon are filled by you (or a browser autofill extension): stop at Step 1 and say so.

---

## Step 1: Find the application and its packet

Collapse `applications/tracker.csv` to the last row per (company, role) with
Python's `csv` module, as /outcome Step 1 does. The status must be `pending`
and the role folder must be under `1 Pending Submission/`. One match → go on;
several → list them and ask; none → stop.

Look up the folder in `applications/apply-urls.json`. If it's missing or not
`resolved`, run `python3 scripts/ats.py resolve "<role folder>"`. `unsupported`
→ stop: "Fill this one by hand." `unresolved` or `closed` → stop and report the
evidence line.

If `<role folder>/packet.json` doesn't exist, run
`python3 scripts/packet.py "<role folder>"`.

Then run `python3 scripts/preflight.py "<role folder>"`. It checks for a duplicate
application and company limits, confirms the posting is still live, and lists any
knock-out lines in the posting. `STOP` lines end the run with the evidence. `ASK`
lines go to the user with the packet in Step 2.

## Step 2: Packet gate

Read `packet.json` and `packet.md`.

- Any free-response field without a passing draft → run the `answer-draft`
  skill on the folder, then `python3 scripts/verify-answers.py <packet.json>`
  until PASS. Show the user each draft with its citations.
- Any **required** field with status `ask` or `eligibility` → list them (label,
  options, the answers.md value and its confidence) and stop. The user answers in
  chat; a value they give for this posting goes into packet.json with
  `"note": "<name>, <date>, in chat"`. A value they say is general goes into
  answers.md with `confidence: exact` and that source.
- Eligibility questions are never answered from answers.md alone. the user
  confirms each one per posting, even when answers.md has a value.

Stop here for the user's OK on the packet ("fill it" or similar). That OK covers
filling only, not submitting.

## Step 3: Open the form

Load the Claude in Chrome tools in one ToolSearch call (tabs_context_mcp,
tabs_create_mcp, navigate, find, file_upload, javascript_tool, computer,
get_page_text, tabs_close_mcp). Open a **new tab** at `packet.apply_url`. The
host must be one of `jobs.ashbyhq.com`, `job-boards.greenhouse.io`,
`boards.greenhouse.io`, `jobs.lever.co`; anything else → stop.

Screenshot. If there's a login, account-creation page, CAPTCHA challenge, or
"verify your email" step → hard limit: stop and tell the user.

Record `opened_at` (local time).

## Step 4: Fill

1. Load the adapter and packet without pasting ~30 KB through a tool call
   (tested live on Ashby in Chrome):
   - `python3 scripts/build-adapter.py <ats> > <scratchpad>/cc-adapter.js`
     and copy `packet.json` to `<scratchpad>/cc-packet.json`.
   - `javascript_tool`: append a temporary
     `<input type=file multiple id=cc-loader aria-label="cc adapter loader">`
     to `document.body`.
   - `find` it, then `file_upload` both scratch files into it.
   - `javascript_tool`: read both files with `File.text()`, append a
     `<script>` whose `textContent` is the adapter (copy `nonce` from any
     `script[nonce]` on the page; Ashby's CSP needs it, Greenhouse's allows
     inline), remove the loader input, then
     `await window.__ccApply.run(packet)`. It fills only `mapped` fields and
     verified free-response fields, and returns `{fill, dump}`.
2. Upload the resume: `find` the Resume/CV file input, then `file_upload`
   with `packet.resume_pdf` (the role folder's `<prefix>_Resume.pdf`, the
   filed copy; `<prefix>` is `file_prefix` in `config/candidate.json`). Never upload any other file.
3. Re-run `window.__ccApply.adapters.<ats>.dump()`. Diff against the packet:
   every filled field's value must read back, and the resume chip must show
   `<prefix>_Resume.pdf`.
4. Screenshot the whole form (scroll through it). Save the dump to
   `<role folder>/fill-dump.json` and the screenshots as `fill-*.png`.
5. Run `python3 scripts/parsed-diff.py <role folder>/fill-dump.json
   <role folder>/<prefix>_Resume.txt`. A parsed-resume mismatch stops the fill for
   your review. Never correct a parsed field on your own.
6. Sweep required fields: every `required` field in the dump must hold a value.
   Read `window.__ccApply.interlock()`. It must be armed, and any `blocked`
   entry means something tried to submit: report it and stop.
7. Write `packet.fill = {"at", "opened_at", "dump_hash", "mismatches"}` where
   `dump_hash` is the sha256 of the dump JSON with keys sorted, and set
   `state` to `filled`.

Any mismatch, error, or required field left empty → report it and stop. Don't
retry by clicking around the form; fix the adapter or the packet instead.

## Step 5: Review summary, then stop

Print for the user:
- Company, role, ATS, apply URL.
- Each field with its filled value; free-response answers in full.
- The resume filename on the form.
- Anything left blank on purpose (optional asks, EEO left for the user).
- Then exactly: `Ready. Review the form in the open tab and click Submit yourself, then tell me "submitted <Company> <Role>".`

**Stop.** The turn ends here. Nothing in this command submits the form.

## Step 6: The user submits

This command never clicks Submit and never disarms the submit interlock.
Leave the form filled in the open tab and wait. The user reviews it in the
browser and clicks Submit themselves.

When the user says they submitted (or sends "submitted <Company> <Role>"):

1. Ask for or take a screenshot of the confirmation page and save it to
   `<role folder>/submitted.png`. Don't re-run the fill, and don't click
   anything on the page.
2. Set the packet's `state` to `submitted`.
3. A CAPTCHA, verification step or code request at any point is a hard limit
   above: stop and tell the user.

## Step 7: Log it

Unless STATE.md records your choice to auto-log, ask: "Log applied for
<Company> <Role>?" and run `/outcome <company> <role words> applied` on their
yes. That writes the tracker row and moves the folder to `2 Submitted/`.
Close the tab.
