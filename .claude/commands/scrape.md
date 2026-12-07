# /scrape — Pull new postings from the internship boards into jobs/inbox/

Run the board sync and report what it found. `$ARGUMENTS` passes through to
the script (e.g. `--board <README url>` or `--readme <file>`).

```bash
python3 scripts/sync-boards.py $ARGUMENTS
```

- The script reads each board README, writes one
  `jobs/inbox/<company>-<role-slug>.md` per new posting (YAML frontmatter:
  company, role, location, url, date_posted, track, source, status: new) and
  records every url in `jobs/seen.json`, so a posting is only ever new once.
- It prints a JSON summary. Report it as:

  ```
  New postings: <swe + pm>  (swe: <n>, pm: <n>)
  Already seen: <n> · Closed rows skipped: <n> · Board errors: <list or none>
  ```

  Then list the new files, grouped by track.
- If it exits with `BLOCKED: no board URLs`, say so and stop. The fix is you
  adding internship README URLs to `BOARDS` in `scripts/sync-boards.py`. Don't
  guess URLs.

Track is inferred from the role title only (product manager/management, APM,
product owner → pm; everything else → swe). `/rank` re-infers it from the full
posting. Inbox files hold board metadata, not posting text. Paste the posting
into the file before running `/rank` on it.

Never edit `jobs/seen.json` by hand. To re-surface a posting, delete its entry
there and re-run.
