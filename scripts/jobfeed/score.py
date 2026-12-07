"""Explainable scoring.

score = Σ component × weight  (role 30, company 20, fresh 15, skills 15,
                               location 10, fit 10)
        + bonuses (warm tie, boosted company/keyword, autofill-ready, pay,
                   learned affinity)
        − penalties (grad-year mismatch, PhD/Master's-only, clearance)

Every point that moves a score leaves a human-readable reason, and the page
shows the component breakdown as a bar.
"""

from __future__ import annotations

import re
import time
from collections import Counter, defaultdict

import config
from sources import norm_company, norm_title

US_STATES = set(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split()
)
INTL_RE = re.compile(
    r"\b(canada|toronto|vancouver|montreal|waterloo|ontario|uk|united kingdom|london|ireland|dublin|"
    r"germany|berlin|munich|france|paris|netherlands|amsterdam|india|bengaluru|bangalore|hyderabad|"
    r"singapore|japan|tokyo|china|shanghai|beijing|hong kong|taiwan|korea|seoul|australia|sydney|"
    r"israel|tel aviv|poland|warsaw|spain|madrid|mexico|brazil|switzerland|zurich|sweden|stockholm|"
    r"denmark|copenhagen|czech|prague|romania|portugal|lisbon|italy|milan|philippines|vietnam|emea|apac)\b",
    re.I,
)
EXCLUDE_TITLE = re.compile(
    r"\b(senior|sr\.?|staff|principal|lead|director|head of|vp|manager(?! intern)|new grad|"
    r"phd|ph\.d|postdoc|doctoral|mba)\b",
    re.I,
)
PAST_TERM = re.compile(r"\b(spring|summer|fall|winter)\s+(20(?:1\d|2[0-6]))\b", re.I)
FUTURE_SUMMER = re.compile(r"\bsummer\s+2027\b", re.I)
OFF_SEASON = re.compile(r"\b(fall|winter|spring)\s+2027\b|\bco-?op\b", re.I)

AUTOFILL_ATS = {"greenhouse", "ashby", "lever"}


def merged_prefs(saved: dict | None) -> dict:
    prefs = {k: (v.copy() if isinstance(v, (dict, list)) else v) for k, v in config.DEFAULT_PREFS.items()}
    for k, v in (saved or {}).items():
        if k == "familyWeights" and isinstance(v, dict):
            prefs["familyWeights"].update({fk: float(fv) for fk, fv in v.items()})
        elif k in prefs and v is not None:
            prefs[k] = v
    return prefs


# --------------------------------------------------------------------------
# Classification
# --------------------------------------------------------------------------


def classify(job: dict) -> dict:
    title = job["title"].lower()
    for fam in config.ROLE_FAMILIES:
        if any(re.search(p, title) for p in fam["patterns"]):
            return fam
    key = config.CATEGORY_FALLBACK.get(job.get("category", ""))
    if key:
        return next(f for f in config.ROLE_FAMILIES if f["key"] == key)
    return config.OTHER_FAMILY


def company_tier(name: str) -> tuple[str | None, float | None]:
    n = norm_company(name)
    if any(n == x or n.startswith(x + " ") for x in config.NOT_TIERED):
        return None, None
    if n in config.COMPANY_TIERS:
        return config.COMPANY_TIERS[n]
    words = n.split()
    for i in range(len(words) - 1, 0, -1):
        prefix = " ".join(words[:i])
        if len(prefix) >= 3 and prefix in config.COMPANY_TIERS:
            return config.COMPANY_TIERS[prefix]
    return None, None


def warm_tie(name: str) -> str | None:
    n = norm_company(name)
    for key, why in config.WARM_TIES.items():
        if n == key or n.startswith(key + " "):
            return why
    return None


def location_score(locs: list[str], prefs: dict) -> tuple[float, str]:
    if not locs:
        return prefs["otherUSWeight"], ""
    best, label = -1.0, ""
    for loc in locs:
        low = loc.lower()
        w, lab = None, loc
        for p in prefs["locations"]:
            if p["match"].lower() in low:
                w = float(p["weight"])
                break
        if w is None:
            if "remote" in low:
                w, lab = prefs["remoteWeight"], "Remote"
            elif INTL_RE.search(loc) and not re.search(r"\b(usa|united states|us)\b", low):
                w = prefs["intlWeight"]
            else:
                m = re.search(r",\s*([A-Z]{2})\b", loc)
                w = prefs["otherUSWeight"] if (m and m.group(1) in US_STATES) or "united states" in low else prefs["otherUSWeight"] * 0.9
        if w > best:
            best, label = w, lab
    return best, label


def freshness(posted: int, now: float) -> tuple[float, str]:
    if not posted:
        return 0.3, "Posting date unknown"
    days = (now - posted) / 86400
    if days < 1:
        return 1.0, "Posted today"
    if days < 3:
        return 0.88, f"Posted {int(days)}d ago"
    if days < 7:
        return 0.68, f"Posted {int(days)}d ago"
    if days < 14:
        return 0.42, f"Posted {int(days)}d ago"
    if days < 30:
        return 0.2, f"Posted {int(days)}d ago"
    return 0.05, f"Posted {int(days)}d ago"


def skills_match(desc: str) -> tuple[float, list[str], list[str]]:
    low = (desc or "").lower()
    matched, weight = [], 0.0
    for name, (pat, w) in config.SKILLS_HAVE.items():
        if re.search(pat, low):
            matched.append(name)
            weight += w
    gaps = [name for name, pat in config.SKILLS_GAP.items() if re.search(pat, low)]
    s = (weight + 0.6) / (weight + 0.8 * len(gaps) + 1.2)
    return max(0.0, min(1.0, s)), matched, gaps


# --------------------------------------------------------------------------
# Learning from your own triage actions
# --------------------------------------------------------------------------

RESPONDED = {"oa", "oa_submitted", "screen", "interview", "final", "offer", "accepted"}
APPLIED_OR_LATER = RESPONDED | {"applied", "rejected", "ghosted", "withdrawn"}


class Learned:
    """Affinities derived from triage (skip/star) and tracked applications."""

    def __init__(self, triage: dict, apps: list[dict]):
        self.company = Counter()
        self.family_up = Counter()
        self.family_down = Counter()
        self.loc_skips = Counter()
        self.skipped_ids = set()
        self.starred_ids = set()
        self.tracked_keys = set()
        self.tracked_urls = set()
        self.tracked_ids = set()

        for jid, t in (triage or {}).items():
            action, reason = t.get("action"), t.get("reason") or ""
            cname = norm_company(t.get("company", ""))
            fam = t.get("family") or ""
            if action == "skip":
                self.skipped_ids.add(jid)
                if reason == "company":
                    self.company[cname] -= 3
                elif reason == "role" and fam:
                    self.family_down[fam] += 1
                elif reason == "location":
                    for loc in t.get("locations") or []:
                        self.loc_skips[loc.lower()] += 1
            elif action == "star":
                self.starred_ids.add(jid)
                self.company[cname] += 1
                if fam:
                    self.family_up[fam] += 1

        fam_total, fam_resp = Counter(), Counter()
        for a in apps or []:
            cname = norm_company(a.get("company", ""))
            self.tracked_keys.add(f"{cname}|{norm_title(a.get('title', ''))}")
            if a.get("url"):
                self.tracked_urls.add(a["url"].split("?")[0].rstrip("/"))
            if a.get("jobId"):
                self.tracked_ids.add(a["jobId"])
            self.company[cname] += 1
            fam = a.get("family") or ""
            if fam:
                self.family_up[fam] += 1
                if a.get("status") in APPLIED_OR_LATER:
                    fam_total[fam] += 1
                    if a.get("status") in RESPONDED or a.get("furthest") in RESPONDED:
                        fam_resp[fam] += 1

        total = sum(fam_total.values())
        overall = (sum(fam_resp.values()) / total) if total else 0
        self.family_outcome = {}
        for fam, n in fam_total.items():
            if n >= 6 and total >= 12:
                rate = fam_resp[fam] / n
                self.family_outcome[fam] = (max(-3.0, min(3.0, (rate - overall) * 20)), rate, n)

    def is_tracked(self, job: dict) -> bool:
        if job["id"] in self.tracked_ids:
            return True
        if job["url"].split("?")[0].rstrip("/") in self.tracked_urls:
            return True
        return f"{norm_company(job['company'])}|{norm_title(job['title'])}" in self.tracked_keys

    def family_mult(self, fam: str) -> float:
        return max(0.6, min(1.15, 1 + 0.03 * self.family_up[fam] - 0.07 * self.family_down[fam]))


# --------------------------------------------------------------------------
# Filters and scoring
# --------------------------------------------------------------------------


def prefilter(job: dict, prefs: dict, learned: Learned, now: float) -> str | None:
    """Return a reason string to drop the job, or None to keep it."""
    if not job["active"]:
        return "closed"
    if job["postedAt"] and (now - job["postedAt"]) / 86400 > prefs["maxAgeDays"]:
        return "too old"
    terms = " ".join(job["terms"])
    blob = f"{job['title']} {terms}"
    if PAST_TERM.search(blob) and not re.search(r"\b20(2[7-9])\b", blob):
        return "past term"
    if EXCLUDE_TITLE.search(job["title"]):
        return "level"
    fam = classify(job)
    if prefs["familyWeights"].get(fam["key"], 0.25) <= 0.01:
        return "family off"
    cname = norm_company(job["company"])
    if any(norm_company(b) == cname for b in prefs["companyBlock"]):
        return "blocked company"
    if learned.company[cname] <= -3:
        return "skipped company"
    tl = job["title"].lower()
    if any(k.lower() in tl for k in prefs["keywordBlock"] if k):
        return "blocked keyword"
    if job["id"] in learned.skipped_ids:
        return "skipped"
    if learned.is_tracked(job):
        return "tracked"
    if prefs.get("workAuth") == "needs-sponsorship" and job.get("sponsorship") in (
        "Does Not Offer Sponsorship",
        "U.S. Citizenship is Required",
    ):
        return "no sponsorship"
    locs = job["locations"]
    if locs and all(INTL_RE.search(l) and "remote" not in l.lower() for l in locs) and prefs["intlWeight"] < 0.1:
        return "international"
    return None


def score_job(job: dict, prefs: dict, learned: Learned, now: float) -> dict:
    W = config.WEIGHTS
    fam = classify(job)
    reasons: list[str] = []
    flags: list[str] = []
    adj: list[tuple[str, float]] = []

    # Role
    fw = float(prefs["familyWeights"].get(fam["key"], 0.25))
    mult = learned.family_mult(fam["key"])
    role = min(1.0, fw * mult)
    if fw >= 0.9:
        reasons.append(f"{fam['label']}: a top-priority role family")
    if mult > 1.02:
        reasons.append(f"You've starred or tracked {learned.family_up[fam['key']]} {fam['label'].lower()} roles")
    elif mult < 0.98:
        flags.append(f"You've passed on {learned.family_down[fam['key']]} similar roles")

    # Company
    tier, tval = company_tier(job["company"])
    if tier == "D":
        comp = float(prefs["defenseCompany"])
    elif tval is not None:
        comp = tval
        if tier == "S":
            reasons.append("Top-tier company")
    else:
        comp = float(prefs["unknownCompany"])
    warm = warm_tie(job["company"])
    if warm:
        comp = max(comp, 0.9)
        adj.append(("Warm tie", 4))
        reasons.insert(0, warm)
    cname = norm_company(job["company"])
    if any(norm_company(b) == cname for b in prefs["companyBoost"]):
        comp = 1.0
        adj.append(("Boosted company", 4))
        reasons.insert(0, "On your boosted companies list")
    if learned.company[cname] > 0:
        pts = min(4.0, 1.5 * learned.company[cname])
        adj.append(("Company you've engaged with", pts))

    # Freshness
    fresh, fresh_label = freshness(job["postedAt"], now)
    if fresh >= 0.88:
        reasons.append(fresh_label)

    # Location
    loc, loc_label = location_score(job["locations"], prefs)
    if loc >= 0.9 and loc_label:
        reasons.append(loc_label)
    if any(learned.loc_skips[l.lower()] >= 2 for l in job["locations"]):
        adj.append(("Location you've skipped", -4))

    # Fit: term + JD eligibility
    terms = " ".join(job["terms"]) + " " + job["title"]
    if FUTURE_SUMMER.search(terms):
        fit = 1.0
    elif OFF_SEASON.search(terms):
        fit = float(prefs["offSeasonWeight"])
        flags.append("Off-season term (not the summer window)")
    else:
        fit = 0.75
    if re.search(r"\b(resident|residency|fellow(ship)?|apprentice)\b", job["title"], re.I):
        fit = min(fit, 0.5)
        adj.append(("Residency / fellowship", -8))
        flags.append("Residency or fellowship, not a standard internship")
    if re.search(r"\bmaster'?s\b|\bm\.s\.\b|\bgraduate (student|intern)", job["title"], re.I):
        adj.append(("Master's-level title", -15))
        flags.append("Master's students (per title)")
    degs = job.get("degrees") or []
    if degs and "Bachelor's" not in degs:
        adj.append(("Graduate degree only", -15))
        flags.append(f"{'/'.join(degs)} only")

    # Skills + JD signals
    jd = job.get("jd")
    if jd:
        sk, matched, gaps = skills_match(job.get("description", ""))
        if len(matched) >= 5:
            reasons.append(f"{len(matched)} of your skills appear in the JD")
        for p in jd["positives"]:
            if p.startswith("Grad window"):
                reasons.insert(0, p)
            else:
                reasons.append(p)
        if jd.get("gradMatch") is False:
            fit = 0.0
            adj.append(("Grad year mismatch", -12))
        if jd.get("phdOnly"):
            adj.append(("PhD-level", -25))
        elif jd.get("mastersOnly"):
            adj.append(("Master's-level", -15))
        if jd.get("clearance") and prefs.get("penalizeClearance", True):
            adj.append(("Clearance required", -6))
        flags.extend(f for f in jd["flags"] if f not in flags)
        hourly = jd.get("hourly")
        if hourly and hourly >= 60:
            adj.append(("Pay ≥ $60/hr", 3))
        elif hourly and hourly >= 45:
            adj.append(("Pay ≥ $45/hr", 2))
    else:
        sk, matched, gaps = 0.5, [], []

    if any(k.lower() in job["title"].lower() for k in prefs["keywordBoost"] if k):
        adj.append(("Boosted keyword", 4))
        reasons.insert(0, "Matches a boosted keyword")
    ats = (job.get("atsRef") or {}).get("ats")
    if ats in AUTOFILL_ATS:
        adj.append(("Autofill-ready", 2))
    out_adj = learned.family_outcome.get(fam["key"])
    if out_adj and abs(out_adj[0]) >= 0.5:
        adj.append((f"Your {fam['label'].lower()} response rate", round(out_adj[0], 1)))
    if job.get("sponsorship") == "U.S. Citizenship is Required" and "US citizenship / export control" not in flags:
        flags.append("US citizenship required")

    breakdown = {
        "role": round(role * W["role"], 1),
        "company": round(comp * W["company"], 1),
        "fresh": round(fresh * W["fresh"], 1),
        "skills": round(sk * W["skills"], 1),
        "location": round(loc * W["location"], 1),
        "fit": round(fit * W["fit"], 1),
    }
    total = sum(breakdown.values()) + sum(v for _, v in adj)
    total = round(max(0.0, min(100.0, total)), 1)

    resume = fam.get("resume") or config.SWE_MASTER

    seen_r: list[str] = []
    for r in reasons:
        if r and r not in seen_r:
            seen_r.append(r)

    return {
        "score": total,
        "breakdown": breakdown,
        "adjustments": [{"label": l, "points": v} for l, v in adj],
        "family": fam["key"],
        "familyLabel": fam["label"],
        "tier": tier or "",
        "resume": resume,
        "reasons": seen_r[:5],
        "flags": flags[:5],
        "skillsMatched": matched[:12],
        "skillsGap": gaps[:8],
        "warm": warm or "",
        "ats": ats or "",
        "autofill": ats in AUTOFILL_ATS,
        "location": loc_label,
    }


def select(scored: list[dict], prefs: dict) -> tuple[list[dict], list[dict]]:
    """Top picks with a per-company cap, then the next tier as "more"."""
    cap = int(prefs["perCompanyCap"])
    per_company: defaultdict[str, int] = defaultdict(int)
    picks, rest = [], []
    for j in sorted(scored, key=lambda x: (-x["score"], -x["postedAt"])):
        c = norm_company(j["company"])
        if len(picks) < int(prefs["picksPerDay"]) and per_company[c] < cap:
            per_company[c] += 1
            picks.append(j)
        else:
            rest.append(j)
    return picks, rest[: int(prefs["moreCount"])]


def now_ts() -> float:
    return time.time()
