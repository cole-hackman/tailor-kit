"""Offline tests for scripts/sync-boards.py. Run: python3 -m unittest scripts/test_sync_boards.py"""
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

HERE = pathlib.Path(__file__).resolve().parent
FIX = HERE / "fixtures"
spec = importlib.util.spec_from_file_location("sync_boards", HERE / "sync-boards.py")
sb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sb)

TODAY = "2026-09-23"


def frontmatter(path: pathlib.Path) -> dict:
    block = path.read_text().split("---\n")[1]
    return {k: json.loads(v) for k, v in (line.split(": ", 1) for line in block.strip().splitlines())}


class ParseMarkdown(unittest.TestCase):
    def setUp(self):
        self.rows, self.closed = sb.parse((FIX / "board-markdown.md").read_text(), "md", TODAY)

    def test_rows_and_closed(self):
        self.assertEqual(self.closed, 1)
        self.assertEqual([r["company"] for r in self.rows],
                         ["Acme Robotics", "Acme Robotics", "Globex", "Initech", "Umbrella Labs"])

    def test_continuation_inherits_company_even_after_closed_row(self):
        backend = next(r for r in self.rows if r["url"] == "https://globex.example/careers/7")
        self.assertEqual(backend["company"], "Globex")
        self.assertEqual(backend["role"], "Backend Engineer Intern 🛂")

    def test_fields(self):
        apm = next(r for r in self.rows if r["company"] == "Initech")
        self.assertEqual(apm, {
            "company": "Initech",
            "role": "Associate Product Manager Intern - Summer 2027",
            "location": "NYC; Austin, TX",
            "url": "https://initech.example/apply?id=7&src=board",
            "date_posted": "Sep 15",
            "track": "pm",
            "source": "md",
            "status": "new",
        })

    def test_track(self):
        self.assertEqual([r["track"] for r in self.rows], ["swe", "pm", "swe", "pm", "swe"])


class ParseHtml(unittest.TestCase):
    def setUp(self):
        self.rows, self.closed = sb.parse((FIX / "board-html.md").read_text(), "html", TODAY)

    def test_rows(self):
        self.assertEqual(self.closed, 1)
        self.assertEqual(len(self.rows), 2)
        swe, pm = self.rows
        self.assertEqual((swe["company"], swe["track"]), ("Hooli", "swe"))
        self.assertEqual(swe["url"], "https://hooli.example/jobs/1?utm_source=Simplify&ref=Simplify")
        self.assertEqual(swe["date_posted"], "0d before 2026-09-23")
        self.assertEqual((pm["company"], pm["track"]), ("Hooli", "pm"))
        self.assertEqual(pm["location"], "Portland, OR; SF; NYC")
        self.assertEqual(pm["date_posted"], "2mo before 2026-09-23")


class Sync(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.jobs = pathlib.Path(self.tmp.name) / "jobs"
        self.readmes = [(n, (FIX / n).read_text()) for n in ("board-markdown.md", "board-html.md")]

    def tearDown(self):
        self.tmp.cleanup()

    def test_first_run_writes_inbox_and_seen(self):
        s = sb.sync(self.readmes, self.jobs, TODAY)
        self.assertEqual(s["new"], {"swe": 3, "pm": 3})
        self.assertEqual(s["closed"], 2)
        self.assertEqual(s["already_seen"], 1)  # Umbrella Labs reuses Acme's url
        names = sorted(p.name for p in (self.jobs / "inbox").iterdir())
        self.assertIn("acme-robotics-software-engineering-intern.md", names)
        self.assertIn("globex-backend-engineer-intern.md", names)
        self.assertEqual(len(names), 6)
        fm = frontmatter(self.jobs / "inbox" / "hooli-product-management-intern.md")
        self.assertEqual(list(fm), ["company", "role", "location", "url", "date_posted", "track", "source", "status"])
        self.assertEqual(fm["status"], "new")
        seen = json.loads((self.jobs / "seen.json").read_text())
        self.assertEqual(len(seen), 6)
        self.assertEqual(seen["https://hooli.example/jobs/2"]["first_seen"], TODAY)

    def test_second_run_is_deduped(self):
        sb.sync(self.readmes, self.jobs, TODAY)
        s = sb.sync(self.readmes, self.jobs, "2026-09-24")
        self.assertEqual(s["new"], {"swe": 0, "pm": 0})
        self.assertEqual(s["already_seen"], 7)
        self.assertEqual(len(list((self.jobs / "inbox").iterdir())), 6)

    def test_name_collision_gets_suffix(self):
        dup = "| Company | Role | Location | Link | Date Posted |\n|-|-|-|-|-|\n" \
              "| **Acme** | SWE Intern | A | [Apply](https://a.example/1) | Sep 1 |\n" \
              "| ↳ | SWE Intern | B | [Apply](https://a.example/2) | Sep 1 |\n"
        sb.sync([("dup", dup)], self.jobs, TODAY)
        self.assertEqual(sorted(p.name for p in (self.jobs / "inbox").iterdir()),
                         ["acme-swe-intern-2.md", "acme-swe-intern.md"])


class Cli(unittest.TestCase):
    def test_no_boards_is_a_named_blocker(self):
        # BOARDS is populated in the script, so empty it here instead of relying on it.
        saved, sb.BOARDS = sb.BOARDS, []
        try:
            with tempfile.TemporaryDirectory() as d, \
                    unittest.mock.patch.object(sys, "argv", ["sync-boards.py", "--jobs-dir", d]):
                with self.assertRaises(SystemExit) as cm:
                    sb.main()
        finally:
            sb.BOARDS = saved
        self.assertIn("BLOCKED: no board URLs", str(cm.exception))

    def test_readme_flag_runs_offline(self):
        with tempfile.TemporaryDirectory() as d:
            run = subprocess.run([sys.executable, str(HERE / "sync-boards.py"), "--jobs-dir", d,
                                  "--today", TODAY, "--readme", str(FIX / "board-html.md")],
                                 capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(run.stdout)["new"], {"swe": 1, "pm": 1})


if __name__ == "__main__":
    unittest.main()
