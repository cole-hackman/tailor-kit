"""Offline tests for the ranker: python3 -m unittest scripts/jobfeed/test_jobfeed.py"""

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import candidate  # noqa: E402
import config  # noqa: E402
import run  # noqa: E402
from enrich import extract, hourly_from_pay, strip_html  # noqa: E402
from score import Learned, classify, company_tier, location_score, merged_prefs, prefilter, score_job, select  # noqa: E402
from sources import detect_ats, job_id, make_job, merge, norm_company  # noqa: E402

NOW = time.time()


def job(title="Software Engineer Intern", company="Stripe", **kw):
    base = dict(source="test", company=company, title=title, locations=["Portland, OR"], url="https://x.test/1",
                postedAt=NOW - 3600, terms=["Summer 2027"], category="Software")
    base.update(kw)
    j = make_job(**base)
    j["jd"] = None
    return j


class Classify(unittest.TestCase):
    def fam(self, title, category=""):
        return classify(job(title, category=category))["key"]

    def test_families(self):
        cases = {
            "Software Engineer Intern": "swe",
            "Machine Learning Engineer Intern": "swe_ai",
            "AI Product Manager Intern": "pm",
            "AI Consulting Program Product Owner Intern": "pm",
            "Data Engineer Intern": "data_eng",
            "Data Scientist Intern": "data_sci",
            "Applied Scientist Intern": "research",
            "Research Resident": "research",
            "Quantitative Trader Intern": "quant",
            "AI Associate Intern, Equity Long/Short": "quant",
            "Battery Engineering Intern": "hardware",
            "Embedded Firmware Intern": "hardware",
            "Product Marketing - Agentic Analytics Intern": "business",
            "Library Science Co-op": "business",
            "AI Labs Intern, Emerging Talent": "swe_ai",
            "Software Quality Assurance Intern": "qa",
            "Product Intern, Summer 2027": "pm",
            "Summer 2027 Product Operations Manager Internship": "pm",
            "AI Product Engineer Intern": "product_eng",
            "Product Software Engineer Intern": "product_eng",
        }
        for title, want in cases.items():
            self.assertEqual(self.fam(title), want, title)

    def test_product_and_swe_lead(self):
        fw = config.DEFAULT_PREFS["familyWeights"]
        top = max(fw.values())
        self.assertEqual({k for k, v in fw.items() if v == top}, {"pm", "product_eng", "swe"})

    def test_category_fallback(self):
        self.assertEqual(self.fam("Intern, Team Blue", "AI/ML/Data"), "swe_ai")


class Companies(unittest.TestCase):
    def test_prefix_lookalikes_are_not_tiered(self):
        self.assertEqual(company_tier("Apple")[0], "S")
        self.assertEqual(company_tier("Apple Bank")[0], None)
        self.assertEqual(company_tier("Sierra Space")[0], None)

    def test_norm(self):
        self.assertEqual(norm_company("Stripe, Inc."), "stripe")
        self.assertEqual(norm_company("Scale AI"), "scale ai")

    def test_tiers(self):
        self.assertEqual(company_tier("Anthropic")[0], "S")
        self.assertEqual(company_tier("Amazon Web Services")[0], "S")
        self.assertEqual(company_tier("Northrop Grumman")[0], "D")
        self.assertEqual(company_tier("Some Startup Nobody Knows"), (None, None))
        self.assertEqual(company_tier("X")[0], "A")

    def test_stable_ids(self):
        self.assertEqual(job_id("Stripe, Inc.", "Software Engineer Intern (Summer 2027)"),
                         job_id("Stripe", "Software Engineer Internship"))


class Ats(unittest.TestCase):
    def test_detect(self):
        self.assertEqual(detect_ats("https://job-boards.greenhouse.io/stripe/jobs/123")["ats"], "greenhouse")
        a = detect_ats("https://jobs.ashbyhq.com/ramp/5fe3697d-b5b3-4772-9de4-1551cb726718/application?embed=true")
        self.assertEqual((a["ats"], a["token"]), ("ashby", "ramp"))
        w = detect_ats("https://ngc.wd1.myworkdayjobs.com/Northrop_Grumman_External_Site/job/X/Intern_R1")
        self.assertEqual((w["ats"], w["tenant"], w["site"]), ("workday", "ngc", "Northrop_Grumman_External_Site"))
        self.assertIsNone(detect_ats("https://careers.example.com/1"))


class Merge(unittest.TestCase):
    def test_prefers_ats_and_earliest(self):
        a = job(url="https://go.vansh.nyc/abc", postedAt=NOW - 100)
        b = job(url="https://job-boards.greenhouse.io/stripe/jobs/9", postedAt=NOW - 5000, description="<p>Python</p>")
        (m,) = merge([a, b])
        self.assertIn("greenhouse", m["url"])
        self.assertEqual(m["postedAt"], int(NOW - 5000))
        self.assertTrue(m["description"])


class Extract(unittest.TestCase):
    def test_grad_window(self):
        e = extract("Candidates graduating between December 2027 and June 2028 are eligible.", {}, 2028)
        self.assertTrue(e["gradMatch"])
        e = extract("Must be graduating in 2026 or 2027.", {}, 2028)
        self.assertFalse(e["gradMatch"])

    def test_flags(self):
        e = extract("CLEARANCE REQUIRED FOR START: No. CLEARANCE TYPE: Top Secret. Must be a U.S. citizen.", {}, 2028)
        self.assertTrue(e["clearance"])
        self.assertTrue(e["citizenship"])
        e = extract("This role is open to PhD students only in the doctoral program.", {}, 2028)
        self.assertTrue(e.get("phdOnly"))
        e = extract("Open to bachelor's and PhD students.", {}, 2028)
        self.assertFalse(e.get("phdOnly"))

    def test_pay(self):
        self.assertEqual(hourly_from_pay("$53 - $57 per hour"), 57)
        self.assertAlmostEqual(hourly_from_pay("$104,000 - $166,000"), 79.8, places=1)
        self.assertAlmostEqual(hourly_from_pay("$9,000/month"), 51.9, places=1)
        e = extract("The hourly rate is $45/hr to $55/hr.", {}, 2028)
        self.assertTrue(e["pay"])

    def test_strip_html(self):
        self.assertEqual(strip_html("&lt;p&gt;Hi&lt;/p&gt;&lt;ul&gt;&lt;li&gt;Python&lt;/li&gt;&lt;/ul&gt;"), "Hi\n• Python")


class Scoring(unittest.TestCase):
    def setUp(self):
        self.prefs = merged_prefs({})
        self.learned = Learned({}, [])

    def test_preferences_shape_scores(self):
        top = score_job(job("Machine Learning Engineer Intern", "Anthropic"), self.prefs, self.learned, NOW)
        mid = score_job(job("Data Scientist Intern", "Acme Widgets"), self.prefs, self.learned, NOW)
        self.assertGreater(top["score"], mid["score"] + 15)
        self.assertEqual(top["resume"], candidate.master("swe").stem)
        self.assertLessEqual(top["score"], 100)

    def test_only_current_masters(self):
        allowed = {config.SWE_MASTER, config.PM_MASTER, None}
        for fam in config.ROLE_FAMILIES + [config.OTHER_FAMILY]:
            self.assertIn(fam["resume"], allowed, fam["key"])
        pm = score_job(job("Associate Product Manager Intern", "Acme Widgets"), self.prefs, self.learned, NOW)
        self.assertEqual(pm["resume"], candidate.master("pm").stem)

    def test_freshness_matters(self):
        new = score_job(job(), self.prefs, self.learned, NOW)
        old = score_job(job(postedAt=NOW - 20 * 86400), self.prefs, self.learned, NOW)
        self.assertGreater(new["score"], old["score"])

    def test_warm_tie(self):
        s = score_job(job(company="Acme Logistics"), self.prefs, self.learned, NOW)
        self.assertEqual(s["reasons"][0], "Former employer (Acme Logistics, summer 2026)")

    def test_grad_mismatch_penalised(self):
        a = job()
        b = job()
        b["jd"] = extract("Must be graduating in 2026 or 2027.", {}, 2028)
        b["description"] = "Must be graduating in 2026 or 2027."
        self.assertGreater(score_job(a, self.prefs, self.learned, NOW)["score"] - score_job(b, self.prefs, self.learned, NOW)["score"], 15)

    def test_location(self):
        self.assertEqual(location_score(["Portland, OR"], self.prefs)[0], 1.0)
        self.assertEqual(location_score(["Remote in USA"], self.prefs)[0], self.prefs["remoteWeight"])
        self.assertEqual(location_score(["London, UK"], self.prefs)[0], self.prefs["intlWeight"])

    def test_filters(self):
        self.assertEqual(prefilter(job("Senior Software Engineer"), self.prefs, self.learned, NOW), "level")
        self.assertEqual(prefilter(job(terms=["Summer 2026"]), self.prefs, self.learned, NOW), "past term")
        self.assertEqual(prefilter(job(postedAt=NOW - 60 * 86400), self.prefs, self.learned, NOW), "too old")
        self.assertEqual(prefilter(job("Mechanical Engineering Intern"), self.prefs, self.learned, NOW), "family off")
        self.assertIsNone(prefilter(job(), self.prefs, self.learned, NOW))
        p = merged_prefs({"companyBlock": ["Stripe Inc"]})
        self.assertEqual(prefilter(job(), p, self.learned, NOW), "blocked company")


class Learning(unittest.TestCase):
    def test_feedback(self):
        prefs = merged_prefs({})
        j = job()
        skipped = Learned({j["id"]: {"action": "skip", "reason": "role", "company": "Stripe", "family": "swe"}}, [])
        self.assertEqual(prefilter(j, prefs, skipped, NOW), "skipped")
        block = Learned({"x": {"action": "skip", "reason": "company", "company": "Stripe"}}, [])
        self.assertEqual(prefilter(job("Data Engineer Intern"), prefs, block, NOW), "skipped company")
        tracked = Learned({}, [{"company": "Stripe, Inc.", "title": "Software Engineer Internship", "status": "applied"}])
        self.assertEqual(prefilter(j, prefs, tracked, NOW), "tracked")
        many_role_skips = Learned({f"id{i}": {"action": "skip", "reason": "role", "family": "swe", "company": f"C{i}"} for i in range(4)}, [])
        self.assertLess(score_job(job("Backend Intern", "Other Co"), prefs, many_role_skips, NOW)["score"],
                        score_job(job("Backend Intern", "Other Co"), prefs, Learned({}, []), NOW)["score"])

    def test_select_caps_companies(self):
        prefs = merged_prefs({"picksPerDay": 3, "perCompanyCap": 1})
        rows = [{"company": c, "score": s, "postedAt": 0} for c, s in [("A", 90), ("A", 89), ("B", 80), ("C", 70)]]
        picks, more = select(rows, prefs)
        self.assertEqual([p["company"] for p in picks], ["A", "B", "C"])
        self.assertEqual(more[0]["score"], 89)


class StateFiles(unittest.TestCase):
    def test_unwrap_export(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "apps"
            p.mkdir()
            (p / "a1.json").write_text(json.dumps({"id": "a1", "version": 3, "data": {"company": "Stripe"}}))
            (p / "a2.json").write_text(json.dumps({"company": "Ramp"}))
            got = run.load_collection(p)
            self.assertEqual(got["a1"]["company"], "Stripe")
            self.assertEqual(got["a2"]["company"], "Ramp")


def export_doc(age_h=2.0, **over):
    from datetime import datetime, timezone

    def iso(t):
        return datetime.fromtimestamp(t, timezone.utc).isoformat().replace("+00:00", "Z")

    base = {"status": "open", "outcome": "strong_match", "tracks": ["swe"], "season": "Summer 2027", "remote": False,
            "locations": ["Portland, OR"], "firstSeenAt": iso(NOW - 7200), "publishedAt": None, "closedAt": None,
            "description": "Build services in Python and Go.", "applyUrl": None}
    rows = [
        {**base, "company": "Stripe", "title": "Software Engineer Intern", "url": "https://job-boards.greenhouse.io/stripe/jobs/1"},
        {**base, "company": "Ramp", "title": "Product Manager Intern", "tracks": ["pm"], "remote": True,
         "url": "https://jobs.ashbyhq.com/ramp/0b6f0a3c-1b2c-4d5e-8f90-123456789abc"},
        {**base, "company": "Gone Co", "title": "Software Engineer Intern", "status": "closed", "description": None,
         "closedAt": iso(NOW - 3600), "url": "https://job-boards.greenhouse.io/goneco/jobs/9"},
    ]
    doc = {"contract": "job-export/1", "generatedAt": iso(NOW - age_h * 3600),
           "counts": {"strong_match": 2, "review_needed": 0}, "jobs": rows}
    doc.update(over)
    return doc


def local_get(url, timeout=20, accept=""):
    """sources.http_get stand-in: reads file:// URLs, ignoring the SAS query string."""
    from urllib.parse import unquote, urlparse

    return Path(unquote(urlparse(url).path)).read_bytes()


class JobExport(unittest.TestCase):
    def setUp(self):
        import sources

        saved = (sources.AGGREGATORS, sources.http_get)
        sources.AGGREGATORS, sources.http_get = [], local_get
        self.addCleanup(lambda: setattr(sources, "AGGREGATORS", saved[0]) or setattr(sources, "http_get", saved[1]))

    def test_parse(self):
        from sources import parse_export

        jobs, meta = parse_export(export_doc(), NOW)
        by = {j["company"]: j for j in jobs}
        self.assertEqual(meta["jobs"], 3)
        self.assertEqual(by["Stripe"]["sources"], ["Job export"])
        self.assertEqual(by["Stripe"]["atsRef"]["ats"], "greenhouse")
        self.assertTrue(by["Stripe"]["description"])
        self.assertIn("Remote", by["Ramp"]["locations"])
        self.assertEqual(classify(by["Ramp"])["key"], "pm")
        self.assertFalse(by["Gone Co"]["active"])
        self.assertAlmostEqual(by["Stripe"]["postedAt"], NOW - 7200, delta=2)

    def test_rejects_stale_or_foreign(self):
        from sources import parse_export

        with self.assertRaises(ValueError):
            parse_export(export_doc(age_h=40), NOW)
        with self.assertRaises(ValueError):
            parse_export(export_doc(contract="job-export/2"), NOW)

    def test_export_closure_beats_aggregator(self):
        from sources import parse_export

        export_jobs, _ = parse_export(export_doc(), NOW)
        agg = job("Software Engineer Intern", "Gone Co", source="Simplify")
        agg_open = job("Software Engineer Intern", "Stripe", source="Simplify")
        merged = {j["company"]: j for j in merge([agg, agg_open] + export_jobs)}
        self.assertFalse(merged["Gone Co"]["active"])
        self.assertTrue(merged["Stripe"]["active"])
        self.assertEqual(merged["Stripe"]["sources"], ["Simplify", "Job export"])
        self.assertTrue(merged["Stripe"]["description"])

    def test_fetch_all_reads_export_and_hides_url(self):
        import gzip

        import sources

        with tempfile.TemporaryDirectory() as d:
            gz = Path(d) / "candidates.json.gz"
            gz.write_bytes(gzip.compress(json.dumps(export_doc()).encode()))
            url = gz.as_uri() + "?sv=2024&sig=SECRET"
            jobs, stats = sources.fetch_all(Path(d) / "none.json", log=lambda m: None, export_url=url)
            self.assertEqual(stats["sources"]["Job export"], 3)
            self.assertEqual(stats["export"]["onlyExport"], 3)
            self.assertEqual(stats["export"]["closedByExport"], 1)
            bad = (Path(d) / "missing.gz").as_uri() + "?sv=2024&sig=SECRET"
            _, stats = sources.fetch_all(Path(d) / "none.json", log=lambda m: None, export_url=bad)
            self.assertEqual(len(stats["errors"]), 1)
            self.assertNotIn("SECRET", json.dumps(stats))

    def test_run_reads_secret_from_state(self):
        import gzip

        import sources

        with tempfile.TemporaryDirectory() as d:
            gz = Path(d) / "candidates.json.gz"
            gz.write_bytes(gzip.compress(json.dumps(export_doc()).encode()))
            (Path(d) / "state" / "secrets").mkdir(parents=True)
            url = gz.as_uri() + "?sig=SECRET"
            (Path(d) / "state" / "secrets" / "export.json").write_text(
                json.dumps({"id": "export", "version": 1, "data": {"jobExport": {"url": url}}}))
            rc = run.main(["--state", d + "/state", "--out", d + "/out", "--boards", d + "/none.json", "--no-enrich"])
            self.assertEqual(rc, 0)
            out = (Path(d) / "out" / "run.json").read_text() + (Path(d) / "out" / "feed.json").read_text()
            self.assertNotIn("SECRET", out)
            r = json.loads((Path(d) / "out" / "run.json").read_text())
            self.assertEqual(r["sources"]["Job export"], 3)
            self.assertEqual(r["export"]["picksOnlyExport"], r["picks"])
            self.assertGreaterEqual(r["picks"], 2)


class Bundle(unittest.TestCase):
    def test_round_trip(self):
        import bundle

        b = bundle.pack()
        self.assertEqual(set(b["files"]), set(bundle.FILES))
        self.assertLess(len(json.dumps(b)), 240 * 1024)  # db documents cap at 256 KiB
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "b.json"
            src.write_text(json.dumps({"id": "jobfeed", "version": 2, "data": b}))
            bundle.unpack(str(src), d + "/out")
            self.assertEqual((Path(d) / "out" / "run.py").read_text(), b["files"]["run.py"])
            src.write_text(json.dumps({"files": {"../evil.py": "x"}}))
            with self.assertRaises(SystemExit):
                bundle.unpack(str(src), d + "/out2")


if __name__ == "__main__":
    unittest.main()
