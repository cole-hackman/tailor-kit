#!/usr/bin/env python3
"""Tests for scripts/phrase_check.py.

Run: python3 scripts/test_phrase_check.py   (exit 0 when every case behaves as expected)

A synthetic resume pins the three verdicts, the stemmer, where a hit is reported,
and that the output carries no score, percentage or count (decisions.md 2026-11-20).
The SWE master is a smoke test: it parses and finds its own Skills items.
"""
import re
import sys
import tempfile
from pathlib import Path

S = Path(__file__).resolve().parent
sys.path.insert(0, str(S))
import candidate  # noqa: E402
import phrase_check as pc  # noqa: E402

TEX = r"""
\begin{document}
\section{Experience}
\resumeSubHeadingListStart
\resumeSubheading{Software Engineering Intern}{Jun 2026 -- Sep 2026}{Acme}{Portland, OR}
\resumeItemListStart
\resumeItem{Ran A/B testing on the signup flow with cross functional partners}%
\resumeItem{Built REST APIs in Python for the planning team}%
\resumeItemListEnd
\resumeSubHeadingListEnd
\section{Projects}
\resumeSubHeadingListStart
\resumeProjectHeading{\textbf{Tracker} $|$ \emph{Node.js, PostgreSQL}}{Aug 2026}
\resumeItemListStart
\resumeItem{Deployed the service and managed its CI/CD pipeline}%
\resumeItemListEnd
\resumeSubHeadingListEnd
\section{Skills}
\begin{itemize}
\item{\textbf{Languages}{: Python, SQL, C++, TypeScript/JavaScript}}
\item{\textbf{Tools}{: Linux/Unix, Docker}}
\end{itemize}
\end{document}
"""

fails = []


def expect(name, got, want):
    if got != want:
        fails.append(f"{name}: got {got!r}, want {want!r}")


# Stemmer: inflections meet, written-as-is tokens stay.
for a, b in [("testing", "test"), ("tests", "test"), ("management", "managing"),
             ("manager", "manage"), ("deployment", "deployed"), ("planning", "plan"),
             ("optimization", "optimize"), ("scalability", "scale"), ("apis", "api"),
             ("engineering", "engineer"), ("requirements", "required"), ("services", "service"),
             ("processes", "process"), ("deployments", "deploy")]:
    expect(f"stem {a}~{b}", pc.stem(a), pc.stem(b))
for tok in ["a/b", "ci/cd", "node.js", "c++", "s3"]:
    expect(f"stem keeps {tok}", pc.stem(tok), tok)
expect("stem keeps class", pc.stem("class"), "class")
expect("stem keeps aws", pc.stem("aws"), "aws")
expect("user ~ users", pc.stem("users"), pc.stem("user"))

page = pc.units(TEX)
wheres = [w for w, _ in page]
expect("units: title", "Experience · Acme · title" in wheres, True)
expect("units: bullet 2", "Experience · Acme · bullet 2" in wheres, True)
expect("units: project heading", "Projects · Tracker · heading" in wheres, True)
expect("units: skills row", "Skills · Languages" in wheres, True)

expect("A/B test is a variant", pc.check("A/B test", page),
       ("VARIANT", [("Experience · Acme · bullet 1", "A/B testing")]))
expect("cross-functional is a variant", pc.check("cross-functional", page),
       ("VARIANT", [("Experience · Acme · bullet 1", "cross functional")]))
expect("REST API is a variant", pc.check("REST API", page)[0], "VARIANT")
expect("deployment is a variant", pc.check("deployment", page),
       ("VARIANT", [("Projects · Tracker · bullet 1", "Deployed")]))
expect("Python is exact (case ignored)", pc.check("python", page)[0], "EXACT")
expect("CI/CD is exact", pc.check("CI/CD", page)[0], "EXACT")
expect("Node.js is exact in heading", pc.check("Node.js", page),
       ("EXACT", [("Projects · Tracker · heading", "Node.js")]))
expect("JavaScript is exact inside a slash pair", pc.check("JavaScript", page),
       ("EXACT", [("Skills · Languages", "JavaScript")]))
expect("Linux is exact inside a slash pair", pc.check("Linux", page)[0], "EXACT")
expect("B alone does not split A/B", pc.check("B", page)[0], "ABSENT")
expect("Engineer is a variant in a title", pc.check("Engineer", page),
       ("VARIANT", [("Experience · Acme · title", "Engineering")]))
expect("Kafka is absent", pc.check("Kafka", page), ("ABSENT", []))
expect("Postgres is absent (no synonyms)", pc.check("Postgres", page)[0], "ABSENT")
expect("C# is absent, not C++", pc.check("C#", page)[0], "ABSENT")

expect("split terms", pc.split_terms("A/B test; REST APIs,\nKafka; a/b test"),
       ["A/B test", "REST APIs", "Kafka"])

with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "r.tex"
    p.write_text(TEX, encoding="utf-8")
    out = pc.report(str(p), ["Kafka", "A/B test", "Python"])
    kinds = [ln.split()[0] for ln in out.splitlines()[1:] if ln[:1].isupper() and not ln.startswith("Swap")]
    expect("report order", kinds, ["VARIANT", "ABSENT", "EXACT"])
    expect("no percentage", "%" in out, False)
    expect("no score word", re.search(r"score|match rate|coverage", out, re.I) is not None, False)
    expect("no N of M count", re.search(r"\d+\s*(/|of)\s*\d+", out) is not None, False)
    expect("title hit says fixed", "title is fixed" in pc.report(str(p), ["Engineer"]), True)

master = candidate.master("swe")
if master.exists():
    mp = pc.units(master.read_text(encoding="utf-8"))
    skills = [t for w, t in mp if w.startswith("Skills")]
    expect("master has Skills rows", bool(skills), True)
    first = skills[0].split(",")[0].strip() if skills else "x"
    expect(f"master: {first} is exact", pc.check(first, mp)[0], "EXACT")

if fails:
    print("\n".join(fails))
    sys.exit(1)
print("ok")
