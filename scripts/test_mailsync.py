"""Offline tests for scripts/mailsync.py. No network: Graph and tokens are faked.

Run: python3 -m unittest scripts/test_mailsync.py
"""
import datetime
import importlib.util
import io
import json
import pathlib
import tempfile
import time
import unittest
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("mailsync", HERE / "mailsync.py")
ms = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ms)
mc = ms.mailcode

HEADER = ",".join(["company", "role", "track", "posting_path", "date_posted", "applied_date",
                   "applied_at", "resume_variant", "status", "last_update", "source",
                   "referral", "notes"])
TRACKER_ROWS = [
    ("Persona", "Summer SWE, Intern (2027)", "applied"),
    ("Zoox", "Software Platforms Intern", "applied"),
    ("Zoox", "Software Systems Intern", "pending"),
    ("American Century Investments", "Software Developer Intern", "applied"),
    ("American Century Investments", "Software Developer Intern", "rejected"),
    ("JPMorganChase", "Software Engineer Program", "oa"),
]


def msg(mid, sender, subject, body, name="Recruiting", received="2026-11-07T10:00:00Z",
        ctype="text"):
    return {"id": "AAMk" + mid, "internetMessageId": f"<{mid}@mail>",
            "from": {"emailAddress": {"address": sender, "name": name}},
            "receivedDateTime": received, "subject": subject,
            "body": {"contentType": ctype, "content": body}}


class FakeGraph:
    """Serves pages per folder. pages: {folder: [page, ...]}; a page is a list or (status, body)."""

    def __init__(self, pages, unauthorized_once=False):
        self.pages = {k: list(v) for k, v in pages.items()}
        self.calls = []
        self.unauthorized_once = unauthorized_once
        self.refreshes = 0

    def __call__(self, method, url, form=None, headers=None, timeout=30):
        if form and form.get("grant_type") == "refresh_token":
            self.refreshes += 1
            return 200, {"access_token": "fresh", "refresh_token": "r2", "expires_in": 3600}
        assert method == "GET", method
        self.calls.append((url, dict(headers or {})))
        if self.unauthorized_once:
            self.unauthorized_once = False
            return 401, {"error": {"code": "InvalidAuthenticationToken"}}
        path = urllib.parse.urlparse(url).path
        if path.endswith("/mailFolders/inbox"):
            return 200, {"id": "inbox"}
        folder = path.split("/mailFolders/")[1].split("/")[0]
        if folder not in self.pages:
            return 404, {"error": {"code": "ErrorFolderNotFound"}}
        page = self.pages[folder].pop(0)
        if isinstance(page, tuple):
            return page
        body = {"value": page}
        if self.pages[folder]:
            body["@odata.nextLink"] = f"{ms.GRAPH_ROOT}/me/mailFolders/{folder}/messages?$skip=50"
        return 200, body


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = pathlib.Path(self.tmp.name)
        self.tracker = d / "tracker.csv"
        self.tracker.write_text(HEADER + "\n" + "".join(
            f'{c},"{r}",swe,,,,,,{s},2026-11-01,,,\n' for c, r, s in TRACKER_ROWS))
        self.state = d / "state.json"
        self.token = d / "home" / "token.json"
        self.token.parent.mkdir()
        self.token.write_text(json.dumps({
            "client_id": "cid", "tenant": "consumers", "scope": mc.SCOPE,
            "access_token": "tok", "refresh_token": "r1", "expires_at": time.time() + 3600}))
        self.token.chmod(0o600)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, argv, graph):
        out, err = io.StringIO(), io.StringIO()
        code = ms.main(argv, http=graph, token_path=self.token, stdout=out, stderr=err,
                       tracker=self.tracker, state_path=self.state,
                       today=datetime.date(2026, 11, 9))
        return code, out.getvalue(), err.getvalue()

    def fetch(self, graph, *argv):
        code, out, err = self.run_cli(["fetch", *argv], graph)
        self.assertEqual(code, 0, err)
        return json.loads(out)


class MatchingTests(Base):
    def test_ats_domain_and_company_name_match_noise_does_not(self):
        graph = FakeGraph({"inbox": [[
            msg("1", "no-reply@ashbyhq.com", "Update from Persona", "We will not be moving forward."),
            msg("2", "news@shop.example", "Weekly deals", "Sale on shoes."),
            msg("3", "talent@zoox.com", "Next steps", "We'd like to schedule an interview.",
                name="Zoox Talent"),
        ]], "archive": [[]]})
        res = self.fetch(graph)
        self.assertEqual([m["subject"] for m in res["messages"]],
                         ["Update from Persona", "Next steps"])
        persona, zoox = res["messages"]
        self.assertIn("ats:ashbyhq.com", persona["matched_on"])
        self.assertIn("company:Persona", persona["matched_on"])
        self.assertEqual(len(zoox["candidate_rows"]), 2)  # both Zoox roles, never guessed
        self.assertEqual(res["scanned"], 3)

    def test_closed_rows_only_with_include_closed(self):
        mail = msg("4", "careers@americancentury.com", "Your application",
                   "Thank you for your interest in American Century Investments.")
        res = self.fetch(FakeGraph({"inbox": [[mail]], "archive": [[]]}))
        self.assertEqual(res["matched"], 0)
        res = self.fetch(FakeGraph({"inbox": [[mail]], "archive": [[]]}), "--include-closed")
        self.assertEqual(res["matched"], 1)
        self.assertEqual(res["messages"][0]["candidate_rows"][0]["status"], "rejected")

    def test_alias_matches(self):
        mail = msg("5", "recruiting@jpmchase.com", "Your JPMC HireVue", "Complete it by Friday.")
        res = self.fetch(FakeGraph({"inbox": [[mail]], "archive": [[]]}))
        self.assertEqual(res["messages"][0]["matched_on"], ["company:JPMorganChase"])

    def test_company_named_only_deep_in_footer_is_ignored(self):
        body = "Newsletter.\n" + ("x " * 1200) + "Zoox"
        res = self.fetch(FakeGraph({"inbox": [[msg("6", "a@news.example", "Digest", body)]],
                                    "archive": [[]]}))
        self.assertEqual(res["matched"], 0)

    def test_short_name_counts_in_subject_not_body(self):
        body_only = msg("7", "alerts@jobs.example", "New roles for you",
                        "Zoox is hiring. Visa sponsorship available.")
        subject = msg("8", "alerts@jobs.example", "Zoox application update", "Hi")
        res = self.fetch(FakeGraph({"inbox": [[body_only, subject]], "archive": [[]]}))
        self.assertEqual([m["subject"] for m in res["messages"]], ["Zoox application update"])

    def test_long_name_counts_in_body(self):
        mail = msg("9", "noreply@hr.example", "Application update",
                   "Thank you for applying to JPMorganChase.")
        res = self.fetch(FakeGraph({"inbox": [[mail]], "archive": [[]]}))
        self.assertEqual(res["messages"][0]["matched_on"], ["company:JPMorganChase"])

    def test_applications_flag_finds_unknown_companies(self):
        pages = {"inbox": [[
            msg("10", "jobs@acme-robotics.example", "Thank you for applying to Acme Robotics", "Hi"),
            msg("11", "deals@shop.example", "Weekend sale", "Shoes."),
        ]], "archive": [[]]}
        self.assertEqual(self.fetch(FakeGraph(pages))["matched"], 0)
        res = self.fetch(FakeGraph(pages), "--applications")
        self.assertEqual([m["subject"] for m in res["messages"]],
                         ["Thank you for applying to Acme Robotics"])
        self.assertEqual(res["messages"][0]["matched_on"], ["keyword:applying"])
        self.assertEqual(res["messages"][0]["candidate_rows"], [])

    def test_company_filter(self):
        graph = FakeGraph({"inbox": [[
            msg("1", "no-reply@ashbyhq.com", "Update from Persona", "Hi"),
            msg("3", "talent@zoox.com", "Next steps", "Hi", name="Zoox Talent"),
        ]], "archive": [[]]})
        res = self.fetch(graph, "--company", "zoox")
        self.assertEqual([m["subject"] for m in res["messages"]], ["Next steps"])

    def test_unknown_company_is_an_error(self):
        code, _, err = self.run_cli(["fetch", "--company", "Nope"], FakeGraph({"inbox": [[]]}))
        self.assertEqual(code, 1)
        self.assertIn("no tracker row", err)


class FetchTests(Base):
    def test_pages_folders_dedupe_and_order(self):
        a = msg("1", "no-reply@ashbyhq.com", "Persona A", "x", received="2026-11-08T00:00:00Z")
        b = msg("2", "no-reply@ashbyhq.com", "Persona B", "x", received="2026-11-02T00:00:00Z")
        c = msg("3", "no-reply@ashbyhq.com", "Persona C", "x", received="2026-11-05T00:00:00Z")
        graph = FakeGraph({"inbox": [[a], [b]], "archive": [[c, a]]})
        res = self.fetch(graph)
        self.assertEqual([m["subject"] for m in res["messages"]],
                         ["Persona B", "Persona C", "Persona A"])
        self.assertEqual(res["messages"][1]["folder"], "archive")
        self.assertEqual(len(graph.calls), 3)

    def test_processed_ids_skipped_unless_all(self):
        self.state.write_text(json.dumps({"last_sync": "2026-11-01",
                                          "processed_message_ids": ["graph:<1@mail>"]}))
        pages = {"inbox": [[msg("1", "no-reply@ashbyhq.com", "Persona", "x")]], "archive": [[]]}
        res = self.fetch(FakeGraph(pages))
        self.assertEqual((res["matched"], res["skipped_processed"]), (0, 1))
        self.assertEqual(self.fetch(FakeGraph(pages), "--all")["matched"], 1)

    def test_since_from_state_then_flag_then_default(self):
        graph = FakeGraph({"inbox": [[]], "archive": [[]]})
        self.assertEqual(self.fetch(graph)["since"], "2026-10-10")
        self.state.write_text(json.dumps({"last_sync": "2026-11-08", "processed_message_ids": []}))
        graph = FakeGraph({"inbox": [[]], "archive": [[]]})
        self.assertEqual(self.fetch(graph)["since"], "2026-11-08")
        self.assertIn("receivedDateTime ge 2026-11-08T00:00:00Z",
                      urllib.parse.unquote(graph.calls[0][0]))
        graph = FakeGraph({"inbox": [[]], "archive": [[]]})
        self.assertEqual(self.fetch(graph, "--since", "2026-10-15")["since"], "2026-10-15")

    def test_bad_since(self):
        code, _, err = self.run_cli(["fetch", "--since", "10d"], FakeGraph({"inbox": [[]]}))
        self.assertEqual(code, 1)
        self.assertIn("YYYY-MM-DD", err)

    def test_missing_archive_folder_is_skipped(self):
        graph = FakeGraph({"inbox": [[msg("1", "no-reply@ashbyhq.com", "Persona", "x")]]})
        code, out, err = self.run_cli(["fetch"], graph)
        self.assertEqual(code, 0)
        self.assertIn("no archive folder", err)
        self.assertEqual(json.loads(out)["matched"], 1)

    def test_max_caps_and_warns(self):
        page = [msg(str(i), "no-reply@ashbyhq.com", f"Persona {i}", "x") for i in range(5)]
        code, out, err = self.run_cli(["fetch", "--max", "3"],
                                      FakeGraph({"inbox": [page], "archive": [[]]}))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["capped_folders"], ["inbox"])
        self.assertIn("hit --max 3", err)

    def test_html_body_to_text_and_cap(self):
        html = "<p>Hello</p><p>" + "y" * (ms.BODY_CAP + 50) + "</p>"
        res = self.fetch(FakeGraph({"inbox": [[msg("1", "no-reply@ashbyhq.com", "Persona", html,
                                                     ctype="html")]], "archive": [[]]}))
        m = res["messages"][0]
        self.assertTrue(m["body"].startswith("Hello"))
        self.assertTrue(m["body_truncated"])
        self.assertEqual(len(m["body"]), ms.BODY_CAP)

    def test_requests_text_bodies_with_bearer_token_and_read_only(self):
        graph = FakeGraph({"inbox": [[]], "archive": [[]]})
        self.fetch(graph)
        url, headers = graph.calls[0]
        self.assertEqual(headers["Authorization"], "Bearer tok")
        self.assertIn("text", headers["Prefer"])
        self.assertTrue(url.startswith(ms.GRAPH_ROOT + "/me/mailFolders/inbox/messages?"))

    def test_401_refreshes_once(self):
        graph = FakeGraph({"inbox": [[]], "archive": [[]]}, unauthorized_once=True)
        self.fetch(graph)
        self.assertEqual(graph.refreshes, 1)
        self.assertEqual(graph.calls[-2][1]["Authorization"], "Bearer fresh")

    def test_graph_error_exits_1_without_body(self):
        graph = FakeGraph({"inbox": [(500, {"error": {"code": "ServiceUnavailable",
                                                      "message": "secret detail"}})]})
        code, out, err = self.run_cli(["fetch"], graph)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("ServiceUnavailable", err)
        self.assertNotIn("secret detail", err)

    def test_foreign_next_link_refused(self):
        class Evil(FakeGraph):
            def __call__(self, method, url, form=None, headers=None, timeout=30):
                if "$skip" in url:
                    raise AssertionError("followed a foreign link")
                return 200, {"value": [], "@odata.nextLink": "https://evil.example/steal"}
        code, _, err = self.run_cli(["fetch"], Evil({}))
        self.assertEqual(code, 1)
        self.assertIn("outside graph.microsoft.com", err)

    def test_not_signed_in(self):
        self.token.unlink()
        code, _, err = self.run_cli(["fetch"], FakeGraph({"inbox": [[]]}))
        self.assertEqual(code, 1)
        self.assertIn("mailcode.py login", err)

    def test_writes_nothing(self):
        self.state.write_text(json.dumps({"last_sync": "2026-11-01", "processed_message_ids": []}))
        before = (self.state.read_text(), self.tracker.read_text())
        self.fetch(FakeGraph({"inbox": [[msg("1", "no-reply@ashbyhq.com", "Persona", "x")]],
                              "archive": [[]]}))
        self.assertEqual((self.state.read_text(), self.tracker.read_text()), before)


class CheckTests(Base):
    def test_ok(self):
        code, out, _ = self.run_cli(["check"], FakeGraph({}))
        self.assertEqual((code, out.strip()), (0, "ok"))

    def test_not_signed_in(self):
        self.token.unlink()
        code, _, err = self.run_cli(["check"], FakeGraph({}))
        self.assertEqual(code, 1)
        self.assertIn("login", err)


class NormalizeTests(unittest.TestCase):
    def test_suffixes_and_punctuation(self):
        self.assertEqual(ms.normalize("S&P Dow Jones Indices, LLC"), "s and p dow jones indices")
        self.assertEqual(ms.normalize("Hex Technologies Inc."), "hex technologies")


if __name__ == "__main__":
    unittest.main()
