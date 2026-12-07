"""Offline tests for scripts/mailcode.py. No network: Graph and login are faked.

Run: python3 -m unittest scripts/test_mailcode.py
"""
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import stat
import sys
import tempfile
import time
import unittest
import unittest.mock

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("mailcode", HERE / "mailcode.py")
mc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mc)

REPO = mc.REPO_ROOT

# ---------------------------------------------------------------- fake message payloads

GREENHOUSE_HTML = """<html><head><style>.x{font-size:12px;color:#123456}</style></head><body>
<div style="margin:0 auto;padding:20px 0">
<p>Hi Testy,</p>
<p>Thanks for applying to Acme. To continue, please enter your security code:</p>
<p style="font-size:28px"><strong>482913</strong></p>
<p>This code expires in 10 minutes.</p>
<p>&copy; 2026 Greenhouse Software, Inc. 1 (800) 555-0199</p>
<a href="https://boards.greenhouse.io/acme/jobs/4071234?utm=123456">View job</a>
</div></body></html>"""

ASHBY_HTML = """<table><tr><td style="color:#222222;font-family:Arial">Your verification code is <b>917204</b>.</td></tr></table>
<p>Apply link: https://jobs.ashbyhq.com/acme/bef2e88e-1234/application?ref=554433</p>
<p>Acme HQ, 1 Market St, Suite 4001, San Francisco, CA 94105, +1 (415) 555-0100</p>"""

WORKDAY_TEXT = ("Verification Code: 552910\n"
                "If you did not request this, you can ignore this email. "
                "Requisition ID: 2051134 Job ID: 88213349.")

LEVER_TEXT = "Your Lever sign-in code is 7G2K9Q. It expires soon."


def graph_message(sender, content, subject="", ctype="html"):
    return {
        "from": {"emailAddress": {"address": sender, "name": "Recruiting Team"}},
        "subject": subject,
        "receivedDateTime": "2026-10-29T12:00:00Z",
        "body": {"contentType": ctype, "content": content},
    }


def code_of(content, ctype="html", subject=""):
    msg = graph_message("noreply@greenhouse.io", content, subject, ctype)
    return mc.extract_code(mc.message_text(msg))


class ExtractionTests(unittest.TestCase):
    def test_greenhouse_html_security_code(self):
        self.assertEqual(code_of(GREENHOUSE_HTML, subject="Security code for Acme"), "482913")

    def test_ashby_html_ignores_address_links_and_footer(self):
        self.assertEqual(code_of(ASHBY_HTML), "917204")

    def test_workday_text_ignores_requisition_and_job_ids(self):
        self.assertEqual(code_of(WORKDAY_TEXT, ctype="text"), "552910")

    def test_lever_alphanumeric_code_when_email_says_code(self):
        self.assertEqual(code_of(LEVER_TEXT, ctype="text"), "7G2K9Q")

    def test_alphanumeric_not_used_without_the_word_code(self):
        self.assertIsNone(code_of("Your verification ref is 7G2K9Q.", ctype="text"))

    def test_years_phones_and_order_ids_next_to_a_real_code(self):
        text = ("Order ID 84719203 has been received. Call 425-555-0100 if needed. "
                "Your verification code is 120954. Copyright 2026.")
        self.assertEqual(code_of(text, ctype="text"), "120954")

    def test_order_id_right_before_a_cue_is_not_a_code(self):
        self.assertIsNone(code_of("Order ID 84719203 - verification code not sent.", ctype="text"))

    def test_phone_number_next_to_cue_is_not_a_code(self):
        self.assertIsNone(code_of("Verification helpline: 425-555-0100", ctype="text"))

    def test_no_cue_no_code(self):
        self.assertIsNone(code_of("Copyright 2026. Call 425-555-0100. "
                                  "Order 84719203 shipped. Ticket 1234567 is closed.", ctype="text"))

    def test_zip_code_is_not_a_verification_code(self):
        self.assertIsNone(code_of("Your zip code is 98101.", ctype="text"))
        self.assertEqual(code_of("Ship to zip code 98101. Verification code: 778899", ctype="text"),
                         "778899")

    def test_year_is_not_a_code(self):
        self.assertIsNone(code_of("Copyright 2025. Verification email sent.", ctype="text"))

    def test_entities_and_zero_width_characters(self):
        html_body = ("<p>Your&nbsp;code&nbsp;is:<br><span>&#8203;4&#8203;8&#8203;2"
                     "&#8203;9&#8203;1&#8203;3</span></p>")
        self.assertEqual(code_of(html_body), "482913")

    def test_plain_text_lines_not_mistaken_for_html(self):
        self.assertEqual(code_of("Use code 303344 to finish <signing in>.", ctype="text"),
                         "303344")


class SenderTests(unittest.TestCase):
    def test_aliases_map_to_domains(self):
        self.assertIn("greenhouse-mail.io", mc.resolve_senders("greenhouse"))
        self.assertEqual(mc.resolve_senders("ashby"), ["ashbyhq.com"])
        self.assertEqual(mc.resolve_senders("ashbyhq"), ["ashbyhq.com"])
        self.assertIn("hire.lever.co", mc.resolve_senders("lever"))
        self.assertIn("myworkdayjobs.com", mc.resolve_senders("workday"))
        self.assertEqual(mc.resolve_senders("example.com"), ["example.com"])

    def test_bad_sender_rejected(self):
        with self.assertRaises(mc.MailcodeError):
            mc.resolve_senders("not a domain!")

    def test_domain_matching_is_by_suffix_on_a_dot_boundary(self):
        allowed = ["greenhouse.io", "greenhouse-mail.io"]
        self.assertTrue(mc.domain_allowed("greenhouse.io", allowed))
        self.assertTrue(mc.domain_allowed("us.greenhouse-mail.io", allowed))
        self.assertFalse(mc.domain_allowed("evilgreenhouse.io", allowed))
        self.assertFalse(mc.domain_allowed("greenhouse.io.example.net", allowed))

    def test_non_allowlisted_sender_is_ignored(self):
        msgs = [graph_message("noreply@evil.example", GREENHOUSE_HTML)]
        self.assertEqual(mc.find_code(msgs, ["greenhouse.io"]), (None, 0))

    def test_newest_allowlisted_message_wins(self):
        msgs = [
            graph_message("noreply@evil.example", "Your verification code is 111111."),
            graph_message("noreply@greenhouse.io", "Your verification code is 222222.", ctype="text"),
        ]
        self.assertEqual(mc.find_code(msgs, ["greenhouse.io"]), ("222222", 1))


# ---------------------------------------------------------------- fake Graph and login


class FakeService:
    """Routes HTTP calls. Inbox batches are served in order; the last one repeats."""

    def __init__(self, inbox=None, devicecode=None, device_polls=None, refresh=None):
        self.inbox = list(inbox or [[]])
        self.inbox_calls = []
        self.devicecode = devicecode
        self.device_polls = list(device_polls or [])
        self.refresh = refresh
        self.refresh_calls = 0

    def __call__(self, method, url, form=None, headers=None, timeout=30):
        if url.startswith(mc.GRAPH_INBOX):
            self.inbox_calls.append((url, dict(headers or {})))
            batch = self.inbox.pop(0) if len(self.inbox) > 1 else self.inbox[0]
            if isinstance(batch, tuple):  # (status, body) for an error response
                return batch
            return 200, {"value": batch}
        if url.endswith("/devicecode"):
            return self.devicecode
        if url.endswith("/token") and form and form.get("grant_type") == "urn:ietf:params:oauth:grant-type:device_code":
            return self.device_polls.pop(0)
        if url.endswith("/token") and form and form.get("grant_type") == "refresh_token":
            self.refresh_calls += 1
            return self.refresh
        raise AssertionError(f"unexpected request {method} {url}")


class CodeCommandTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.token_path = pathlib.Path(self.tmp.name) / "mailcode" / "token.json"
        self.write_token(expires_at=int(time.time()) + 3600)
        self.out, self.err = io.StringIO(), io.StringIO()
        self.clock_state = {"t": 0.0}

    def tearDown(self):
        self.tmp.cleanup()

    def write_token(self, expires_at):
        mc.save_token({"client_id": "cid", "tenant": "consumers", "scope": mc.SCOPE,
                       "access_token": "AT-OLD", "refresh_token": "RT-OLD",
                       "expires_at": expires_at}, self.token_path)

    def sleep(self, seconds):
        self.clock_state["t"] += seconds
        self.sleeps.append(seconds)

    def run_code(self, *extra, service):
        self.sleeps = []
        argv = ["code", "--sender", "greenhouse", "--since", "10m", *extra]
        rc = mc.main(argv, http=service, sleep=self.sleep, clock=lambda: self.clock_state["t"],
                     token_path=self.token_path, stdout=self.out, stderr=self.err)
        return rc

    def test_prints_only_the_code(self):
        svc = FakeService(inbox=[[graph_message("noreply@greenhouse.io", GREENHOUSE_HTML,
                                                subject="Your secret subject")]])
        rc = self.run_code("--wait", "0", service=svc)
        self.assertEqual(rc, 0)
        self.assertEqual(self.out.getvalue(), "482913\n")
        combined = self.out.getvalue() + self.err.getvalue()
        for leak in ("Your secret subject", "Greenhouse", "noreply@", "Testy", "Thanks for applying"):
            self.assertNotIn(leak, combined)

    def test_no_code_exits_2_with_empty_stdout(self):
        svc = FakeService(inbox=[[graph_message("noreply@greenhouse.io", "Thanks for applying.")]])
        self.assertEqual(self.run_code("--wait", "0", service=svc), 2)
        self.assertEqual(self.out.getvalue(), "")

    def test_polls_every_five_seconds_until_code_arrives(self):
        svc = FakeService(inbox=[[], [], [graph_message("noreply@greenhouse.io", LEVER_TEXT)]])
        rc = self.run_code("--wait", "120", service=svc)
        self.assertEqual(rc, 0)
        self.assertEqual(self.out.getvalue(), "7G2K9Q\n")
        self.assertEqual(self.sleeps, [5, 5])

    def test_wait_expiry_returns_2(self):
        svc = FakeService(inbox=[[]])
        self.assertEqual(self.run_code("--wait", "10", service=svc), 2)
        self.assertEqual(len(svc.inbox_calls), 3)  # t=0, t=5, t=10

    def test_graph_request_shape(self):
        svc = FakeService(inbox=[[]])
        self.run_code("--wait", "0", service=svc)
        url, headers = svc.inbox_calls[0]
        self.assertTrue(url.startswith(mc.GRAPH_INBOX + "?"))
        self.assertIn("$filter=receivedDateTime%20ge%20", url)
        self.assertIn("$select=from,receivedDateTime,body,subject", url)
        self.assertIn("$orderby=receivedDateTime%20desc", url)
        self.assertIn("$top=10", url)
        self.assertEqual(headers["Authorization"], "Bearer AT-OLD")

    def test_expired_access_token_refreshes_and_rotates_refresh_token(self):
        self.write_token(expires_at=0)
        svc = FakeService(inbox=[[graph_message("noreply@greenhouse.io", GREENHOUSE_HTML)]],
                          refresh=(200, {"access_token": "AT-NEW", "refresh_token": "RT-NEW",
                                         "expires_in": 3600}))
        self.assertEqual(self.run_code("--wait", "0", service=svc), 0)
        self.assertEqual(svc.inbox_calls[0][1]["Authorization"], "Bearer AT-NEW")
        saved = json.loads(self.token_path.read_text())
        self.assertEqual(saved["refresh_token"], "RT-NEW")
        self.assertEqual(stat.S_IMODE(os.stat(self.token_path).st_mode), 0o600)

    def test_graph_401_forces_one_refresh_then_retries(self):
        svc = FakeService(
            inbox=[(401, {"error": {"code": "InvalidAuthenticationToken"}}),
                   [graph_message("noreply@greenhouse.io", GREENHOUSE_HTML)]],
            refresh=(200, {"access_token": "AT-NEW", "refresh_token": "RT-NEW", "expires_in": 3600}))
        self.assertEqual(self.run_code("--wait", "30", service=svc), 0)
        self.assertEqual(svc.refresh_calls, 1)
        self.assertEqual(self.out.getvalue(), "482913\n")

    def test_missing_token_is_an_error_not_a_code(self):
        self.token_path.unlink()
        svc = FakeService()
        self.assertEqual(self.run_code("--wait", "0", service=svc), 1)
        self.assertIn("login", self.err.getvalue())
        self.assertEqual(self.out.getvalue(), "")

    def test_links_flag_is_not_implemented(self):
        with self.assertRaises(SystemExit) as ctx, contextlib.redirect_stderr(io.StringIO()):
            mc.main(["code", "--sender", "greenhouse", "--links"], http=FakeService(),
                    token_path=self.token_path, stdout=self.out, stderr=self.err)
        self.assertEqual(ctx.exception.code, 1)


class LoginTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.token_path = pathlib.Path(self.tmp.name) / "mailcode" / "token.json"
        self.out, self.err = io.StringIO(), io.StringIO()
        self.devicecode = (200, {"device_code": "DC-SECRET", "user_code": "ABCD-EFGH",
                                 "verification_uri": "https://www.microsoft.com/link",
                                 "expires_in": 900, "interval": 5,
                                 "message": "Sign in at the link"})

    def tearDown(self):
        self.tmp.cleanup()

    def test_login_prints_only_url_and_code_and_caches_tokens(self):
        svc = FakeService(devicecode=self.devicecode, device_polls=[
            (400, {"error": "authorization_pending"}),
            (200, {"access_token": "AT-LOGIN", "refresh_token": "RT-LOGIN", "expires_in": 3600}),
        ])
        rc = mc.main(["login", "--client-id", "cid-123"], http=svc, sleep=lambda s: None,
                     token_path=self.token_path, stdout=self.out, stderr=self.err)
        self.assertEqual(rc, 0)
        self.assertEqual(self.out.getvalue().splitlines(),
                         ["Open: https://www.microsoft.com/link", "Code: ABCD-EFGH"])
        combined = self.out.getvalue() + self.err.getvalue()
        for secret in ("DC-SECRET", "AT-LOGIN", "RT-LOGIN"):
            self.assertNotIn(secret, combined)
        saved = json.loads(self.token_path.read_text())
        self.assertEqual(saved["refresh_token"], "RT-LOGIN")
        self.assertEqual(saved["client_id"], "cid-123")
        self.assertEqual(stat.S_IMODE(os.stat(self.token_path).st_mode), 0o600)

    def test_declined_sign_in_is_an_error(self):
        svc = FakeService(devicecode=self.devicecode,
                          device_polls=[(400, {"error": "authorization_declined"})])
        rc = mc.main(["login", "--client-id", "cid"], http=svc, sleep=lambda s: None,
                     token_path=self.token_path, stdout=self.out, stderr=self.err)
        self.assertEqual(rc, 1)
        self.assertIn("authorization_declined", self.err.getvalue())
        self.assertFalse(self.token_path.exists())

    def test_login_without_client_id_is_an_error(self):
        env = {k: v for k, v in os.environ.items() if k != "MAILCODE_CLIENT_ID"}
        missing = pathlib.Path(self.tmp.name) / "no-config.json"
        with unittest.mock.patch.dict(os.environ, env, clear=True), \
                unittest.mock.patch.object(mc, "CONFIG_PATH", missing):
            rc = mc.main(["login"], http=FakeService(), token_path=self.token_path,
                         stdout=self.out, stderr=self.err)
        self.assertEqual(rc, 1)
        self.assertIn("client id", self.err.getvalue())


class TLSTests(unittest.TestCase):
    Paths = __import__("collections").namedtuple("Paths", "cafile capath")

    def test_falls_back_to_macos_bundle_when_python_has_none(self):
        with unittest.mock.patch("ssl.SSLContext.load_verify_locations") as load:
            ctx = mc.ssl_context(self.Paths(None, None), fallback=__file__)
        load.assert_called_once_with(cafile=__file__)
        self.assertEqual(ctx.verify_mode, mc.ssl.CERT_REQUIRED)
        self.assertTrue(ctx.check_hostname)

    def test_keeps_python_bundle_when_present(self):
        with unittest.mock.patch("ssl.SSLContext.load_verify_locations") as load:
            mc.ssl_context(self.Paths("/some/cert.pem", None), fallback=__file__)
        load.assert_not_called()

    def test_certificate_failure_says_so(self):
        err = mc.urllib.error.URLError(mc.ssl.SSLCertVerificationError("unable to get local issuer"))
        with unittest.mock.patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaisesRegex(mc.MailcodeError, "Install Certificates"):
                mc._http("GET", "https://login.microsoftonline.com/x")

    def test_other_network_failure_stays_generic(self):
        with unittest.mock.patch("urllib.request.urlopen",
                                 side_effect=mc.urllib.error.URLError("timed out")):
            with self.assertRaisesRegex(mc.MailcodeError, "network error"):
                mc._http("GET", "https://login.microsoftonline.com/x")


class TokenPathGuardTests(unittest.TestCase):
    def test_repo_path_is_refused(self):
        with self.assertRaises(mc.MailcodeError):
            mc.check_token_path(REPO / "token.json")
        with self.assertRaises(mc.MailcodeError):
            mc.check_token_path(REPO / "docs" / "nested" / "token.json")

    def test_repo_path_reached_through_symlink_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            link = pathlib.Path(tmp) / "token.json"
            link.symlink_to(REPO / "token.json")
            with self.assertRaises(mc.MailcodeError):
                mc.check_token_path(link)

    def test_path_inside_a_git_work_tree_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            (pathlib.Path(tmp) / ".git").mkdir()
            with self.assertRaises(mc.MailcodeError):
                mc.check_token_path(pathlib.Path(tmp) / "mailcode" / "token.json")

    def test_path_outside_repo_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "mailcode" / "token.json"
            self.assertEqual(mc.check_token_path(target), pathlib.Path(os.path.realpath(target)))

    def test_login_refuses_repo_token_path_before_signing_in(self):
        svc = FakeService(devicecode=(200, {"device_code": "DC", "user_code": "X"}))
        out, err = io.StringIO(), io.StringIO()
        rc = mc.main(["login", "--client-id", "cid"], http=svc, sleep=lambda s: None,
                     token_path=REPO / "token.json", stdout=out, stderr=err)
        self.assertEqual(rc, 1)
        self.assertEqual(out.getvalue(), "")  # no URL or code shown
        self.assertFalse((REPO / "token.json").exists())


class ParserTests(unittest.TestCase):
    def test_help_states_the_limits(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit):
            mc.main(["--help"])
        text = buf.getvalue()
        self.assertIn("Magic links are not extracted", text)
        self.assertIn("off until you decide", text)
        self.assertIn("Mail.Read only", text)


if __name__ == "__main__":
    unittest.main()
