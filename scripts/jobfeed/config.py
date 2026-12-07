"""Static knowledge the ranker scores against: your profile, role families,
company tiers, skills, and default preferences.

Preferences saved from the tracker page (`config/prefs` in the artifact db)
override DEFAULT_PREFS key by key, so everything tunable lives there; this file
holds the things that change only when the resumes do.
Names and master file names come from config/candidate.json via scripts/candidate.py.
The values below are a fictional example candidate; replace them with your own.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
try:
    import candidate  # noqa: E402
    _NAME, _SWE, _PM = candidate.NAME, candidate.master("swe").stem, candidate.master("pm").stem
except (ImportError, OSError, KeyError):
    # Running from a bundle (bundle.py), where only the ranker's files exist:
    # bundle.py packs these three values into profile.json beside this file.
    _p = json.loads((HERE / "profile.json").read_text())
    _NAME, _SWE, _PM = _p["name"], _p["swe_master"], _p["pm_master"]

# ---------------------------------------------------------------------------
# Profile (from resumes/master/*.tex)
# ---------------------------------------------------------------------------

PROFILE = {
    "name": _NAME,
    "school": "Example State University",
    "degree": "B.S. Computer Science",
    "grad": "Jun 2027",
    "grad_year": 2027,
    "gpa": 3.71,
    "home": "Portland, OR",
}

# Organisations you have a direct tie to. A posting from one of these gets a
# "warm" bonus and the reason is shown on the card.
WARM_TIES = {
    "acme logistics": "Former employer (Acme Logistics, summer 2026)",
}

# ---------------------------------------------------------------------------
# Role families. Order matters: first match wins, so specific beats general.
# `resume` names the master in resumes/master/ that fits the family best.
# Only the two current masters (STATE 2026-09-23): PM families get the PM
# master, every other family the SWE master. The legacy masters are retired.
# ---------------------------------------------------------------------------

SWE_MASTER = _SWE
PM_MASTER = _PM

ROLE_FAMILIES = [
    {
        "key": "hardware",
        "label": "Hardware",
        "resume": None,
        "patterns": [
            r"\bhardware\b", r"\belectrical\b", r"\bmechanical\b", r"\bembedded\b",
            r"\bfirmware\b", r"\bfpga\b", r"\basic\b", r"\bsilicon\b", r"\bvlsi\b",
            r"\brf\b", r"\banalog\b", r"\bmanufacturing\b", r"\bpcb\b", r"\bchip\b",
            r"\bthermal\b", r"\boptical\b", r"\bphotonics?\b", r"\bpower electronics\b",
            r"\bcivil\b", r"\bchemical\b", r"\bindustrial engineer", r"\baerospace engineer",
            r"\bstructural\b", r"\bpropulsion\b", r"\bbattery\b", r"\bmaterials?\b", r"\bcell engineer", r"\btest engineer", r"\bquality engineer",
            r"\bvalidation engineer", r"\bsupply chain\b", r"\bprocess engineer",
        ],
    },
    {
        "key": "business",
        "label": "Non-engineering",
        "resume": None,
        "patterns": [
            r"\bmarketing\b", r"\bsales\b", r"\baccount(ing|ant)\b", r"\bfinance\b(?! engineer)",
            r"\bhuman resources\b", r"\bhr\b", r"\brecruit", r"\btalent (acquisition|management|development)\b", r"\blegal\b",
            r"\bcommunications\b", r"\bsocial media\b", r"\bbrand\b",
            r"\blibrary\b", r"\b(business|sales|marketing|people|revenue|customer|retail|store) operations\b", r"\bbusiness development\b",
            r"\bcustomer success\b", r"\bprocurement\b", r"\bpolicy\b", r"\bpublic relations\b",
            r"\bgraphic design", r"\bux research", r"\btax\b", r"\baudit\b",
        ],
    },
    {
        "key": "quant",
        "label": "Quant",
        "resume": SWE_MASTER,
        "patterns": [r"\bquant", r"\btrad(er|ing)\b", r"\bportfolio\b", r"\bequit(y|ies)\b", r"\blong/short\b", r"\binvestment\b", r"\basset management\b"],
    },
    {
        "key": "research",
        "label": "AI research",
        "resume": SWE_MASTER,
        "patterns": [
            r"\bresearch (scientist|engineer|intern)\b", r"\bml research", r"\bai research",
            r"\bresearch\b.*\b(ai|ml|machine learning|llm|nlp)\b",
            r"\bapplied scientist\b", r"\bresearch resident", r"\bresidency\b",
        ],
    },
    {
        "key": "pm",
        "label": "Product management",
        "resume": PM_MASTER,
        "patterns": [
            r"\bproduct manag", r"\bassociate product\b", r"\bapm\b", r"\bproduct owner\b",
            r"\btechnical program\b", r"\bprogram manag", r"\bproduct analyst\b",
            r"\bproduct (strategy|operations|ops)\b", r"\bproduct intern",
        ],
    },
    # Before swe_ai so "AI Product Engineer" stays product engineering.
    {
        "key": "product_eng",
        "label": "Product engineering",
        "resume": SWE_MASTER,
        "patterns": [r"\bproduct (software |development )?engineer"],
    },
    {
        "key": "swe_ai",
        "label": "AI / ML engineering",
        "resume": SWE_MASTER,
        "patterns": [
            r"\bmachine learning\b", r"\bml\b", r"\bai\b", r"\bllm", r"\bgenai\b",
            r"\bgenerative\b", r"\bdeep learning\b", r"\bnlp\b", r"\bcomputer vision\b",
            r"\bapplied (ai|ml)\b", r"\bagent", r"\bartificial intelligence\b",
            r"\bmlops\b", r"\binference\b", r"\bperception\b",
        ],
    },
    {
        "key": "data_eng",
        "label": "Data engineering",
        "resume": SWE_MASTER,
        "patterns": [
            r"\bdata engineer", r"\banalytics engineer", r"\bdata platform\b",
            r"\bdata infrastructure\b", r"\betl\b", r"\bdata pipeline",
        ],
    },
    {
        "key": "data_sci",
        "label": "Data science",
        "resume": SWE_MASTER,
        "patterns": [
            r"\bdata scien", r"\bdata analy", r"\bbusiness intelligence\b",
            r"\banalytics\b", r"\bstatistic", r"\bdecision scien",
        ],
    },
    {
        "key": "security",
        "label": "Security",
        "resume": SWE_MASTER,
        "patterns": [r"\bsecurity\b", r"\bcyber", r"\bpenetration\b", r"\bthreat\b"],
    },
    {
        "key": "qa",
        "label": "QA / test",
        "resume": SWE_MASTER,
        "patterns": [r"\bquality assurance\b", r"\bqa\b", r"\bsdet\b", r"\btest(ing)? (engineer|automation|intern)\b"],
    },
    {
        "key": "swe",
        "label": "Software engineering",
        "resume": SWE_MASTER,
        "patterns": [
            r"\bsoftware\b", r"\bswe\b", r"\bsde\b", r"\bbackend\b", r"\bback-end\b",
            r"\bfull[- ]?stack\b", r"\bfrontend\b", r"\bfront-end\b", r"\bweb\b",
            r"\bplatform\b", r"\binfrastructure\b", r"\bdeveloper\b", r"\bdevops\b",
            r"\bsite reliability\b", r"\bsre\b", r"\bcloud\b", r"\bmobile\b", r"\bios\b",
            r"\bandroid\b", r"\bdistributed\b", r"\bsystems engineer", r"\bprogramm",
            r"\bcomputer science\b", r"\bengineering intern\b",
            r"\btechnology intern\b", r"\bapplication", r"\bautomation\b",
        ],
    },
]

OTHER_FAMILY = {"key": "other", "label": "Other", "resume": SWE_MASTER}

# Simplify's own category, used when the title matches nothing.
CATEGORY_FALLBACK = {
    "Software": "swe",
    "Software Engineering": "swe",
    "AI/ML/Data": "swe_ai",
    "Data Science, AI & Machine Learning": "swe_ai",
    "Product": "pm",
    "Product Management": "pm",
    "Quant": "quant",
    "Hardware": "hardware",
    "Hardware Engineering": "hardware",
}

# ---------------------------------------------------------------------------
# Company tiers. Keys are normalised (lowercase, punctuation stripped, common
# suffixes removed — see sources.norm_company). Unknown companies get
# DEFAULT_PREFS["unknownCompany"].
# ---------------------------------------------------------------------------

_TIER_S = """
anthropic openai google deepmind meta apple microsoft amazon nvidia stripe databricks
jane street citadel citadel securities two sigma hudson river trading jump trading
de shaw optiver figma ramp scale ai perplexity cursor anysphere palantir airbnb netflix
linkedin notion linear vercel cloudflare tesla spacex waymo
""".split("\n")

_TIER_A = """
cohere mistral hugging face elevenlabs harvey glean hebbia modal pinecone runway
character ai together ai fireworks ai baseten sierra decagon cognition replit lovable
supabase retool hex writer brex plaid robinhood coinbase datadog mongodb discord
duolingo pinterest dropbox asana lyft doordash instacart samsara verkada rippling gusto
chime affirm anduril applied intuition zoox nuro snowflake twilio reddit snap roblox
unity uber salesforce adobe intuit atlassian shopify block square bloomberg imc
susquehanna sig akuna capital drw virtu tower research five rings old mission
point72 millennium bridgewater blackrock goldman sachs morgan stanley jpmorgan chase
qualcomm amd intel ibm oracle cisco servicenow workday vmware broadcom spotify
grammarly flexport faire benchling watershed mercury navan webflow airtable miro canva
1password okta hashicorp gitlab elastic confluent zillow expedia tableau qualtrics
bytedance tiktok capcut x xai neuralink scale openevidence ziprecruiter yelp etsy
ebay paypal visa mastercard american express capital one wayfair peloton github
twitch riot games epic games valve blizzard activision electronic arts nintendo sony
""".split("\n")

_TIER_B = """
convoy outreach rover remitly smartsheet redfin offerup highspot auth0 f5 avalara
blue origin icertis parallel systems hive drivewealth t mobile boeing nordstrom
costco starbucks alaska airlines expedia group zulily porch tanium dropbox amplitude
mixpanel segment braze klaviyo hubspot zendesk box docusign squarespace wix godaddy
dell hp hewlett packard enterprise micron western digital seagate nutanix pure storage
netapp arista juniper palo alto networks crowdstrike zscaler fortinet sentinelone
splunk new relic dynatrace pagerduty sumo logic fivetran dbt labs astronomer
starburst cockroach labs planetscale neon render railway fly io netlify postman
""".split("\n")

# Defence / government contractors: often clearance-gated. Rated separately so
# the preference is a single dial on the page.
_DEFENSE = """
lockheed martin northrop grumman raytheon rtx general dynamics bae systems l3harris
leidos booz allen hamilton saic caci mitre peraton textron huntington ingalls
sandia national laboratories lawrence livermore los alamos jhuapl johns hopkins applied physics laboratory
""".split("\n")


def _flatten(block):
    names = set()
    for line in block:
        line = line.strip()
        if line:
            names.add(line)
    return names


def _tier_map():
    """Multi-word names make whitespace splitting ambiguous, so tiers are
    listed one-or-more per line and matched by substring in score.company_tier."""
    out = {}
    for tier, block, val in (
        ("S", _TIER_S, 1.0),
        ("A", _TIER_A, 0.8),
        ("B", _TIER_B, 0.62),
        ("D", _DEFENSE, None),
    ):
        for line in _flatten(block):
            out[line] = (tier, val)
    return out


TIER_LINES = _tier_map()

# Single tokens that identify a company on their own (used for the substring
# match against normalised names). Derived from the tier blocks: every line is
# split into candidate names by the curated multi-word list below.
MULTIWORD = [
    "jane street", "citadel securities", "two sigma", "hudson river trading", "jump trading",
    "de shaw", "scale ai", "hugging face", "character ai", "together ai", "fireworks ai",
    "applied intuition", "goldman sachs", "morgan stanley", "capital one", "american express",
    "tower research", "five rings", "old mission", "akuna capital", "riot games", "epic games",
    "electronic arts", "palo alto networks", "new relic", "sumo logic", "dbt labs",
    "cockroach labs", "fly io", "parallel systems", "alaska airlines", "expedia group",
    "blue origin", "t mobile", "pure storage", "western digital", "hewlett packard enterprise",
    "lockheed martin", "northrop grumman", "general dynamics", "bae systems", "booz allen hamilton",
    "huntington ingalls", "sandia national laboratories", "lawrence livermore", "los alamos",
    "johns hopkins applied physics laboratory", "deepmind",
]


def company_names_by_tier():
    """{normalised name: (tier letter, score or None)} covering every name."""
    names = {}
    for line, tv in TIER_LINES.items():
        rest = " " + line + " "
        for mw in sorted(MULTIWORD, key=len, reverse=True):
            if f" {mw} " in rest:
                names[mw] = tv
                rest = rest.replace(f" {mw} ", " ")
        for tok in rest.split():
            names.setdefault(tok, tv)
    return names


COMPANY_TIERS = company_names_by_tier()

# Different companies whose names start with a tiered name; company_tier's
# word-prefix match would otherwise score them as the tiered one.
NOT_TIERED = {
    "apple bank", "cohere health", "sierra nevada", "sierra space", "snap finance",
    "millennium physician", "bloomberg philanthropies",
}

# ---------------------------------------------------------------------------
# Skills. `have` = on your resumes (weight = how central it is to you; edit to match);
# `gap` = commonly requested, not on the resumes. Patterns are regexes over a
# lowercased job description.
# ---------------------------------------------------------------------------

SKILLS_HAVE = {
    "Python": (r"\bpython\b", 1.0),
    "TypeScript": (r"\btypescript\b", 1.0),
    "JavaScript": (r"\bjavascript\b|\bjs\b", 0.9),
    "Java": (r"\bjava\b(?!script)", 0.8),
    "C": (r"(?<![\w+#])c(?![\w+#])(?=[ ,/)]|$)", 0.5),
    "SQL": (r"\bsql\b", 0.9),
    "React": (r"\breact\b", 0.9),
    "Next.js": (r"\bnext\.?js\b", 0.8),
    "Node.js": (r"\bnode(\.js)?\b", 0.8),
    "Express": (r"\bexpress(\.js)?\b", 0.5),
    "Flask": (r"\bflask\b", 0.6),
    "FastAPI": (r"\bfastapi\b", 0.6),
    "PostgreSQL": (r"\bpostgres(ql)?\b", 0.8),
    "REST APIs": (r"\brest(ful)?\b|\bapis?\b", 0.7),
    "WebSockets": (r"\bwebsockets?\b", 0.4),
    "Docker": (r"\bdocker\b|\bcontaineri[sz]", 0.6),
    "CI/CD": (r"\bci/cd\b|\bgithub actions\b|\bcontinuous integration\b", 0.6),
    "Git": (r"\bgit\b|\bgithub\b|\bversion control\b", 0.5),
    "AWS": (r"\baws\b|\bamazon web services\b|\bbedrock\b|\bs3\b|\blambda\b", 0.6),
    "Snowflake": (r"\bsnowflake\b", 0.7),
    "LLMs": (r"\bllms?\b|\blarge language model|\bgpt\b|\bclaude\b|\bgemini\b|\bfoundation model", 1.0),
    "Generative AI": (r"\bgenerative ai\b|\bgenai\b|\bgen ai\b", 1.0),
    "Prompt engineering": (r"\bprompt", 0.9),
    "RAG / retrieval": (r"\brag\b|\bretrieval\b|\bvector (db|database|search)\b|\bembeddings?\b", 0.8),
    "AI agents": (r"\bagents?\b|\bagentic\b|\btool use\b", 0.7),
    "Machine learning": (r"\bmachine learning\b|\bml\b", 0.7),
    "Data pipelines / ETL": (r"\betl\b|\belt\b|\bdata pipelines?\b|\bingestion\b", 0.9),
    "Entity resolution": (r"\bentity (resolution|matching)\b|\bdeduplicat", 0.6),
    "Web scraping": (r"\bscrap(ing|er)\b|\bcrawl", 0.5),
    "Testing": (r"\bunit test|\btesting\b|\bpytest\b|\btest automation\b", 0.6),
    "OAuth / auth": (r"\boauth\b|\bauthentication\b|\bauthorization\b|\bsso\b", 0.6),
    "Supabase": (r"\bsupabase\b", 0.5),
    "Prisma": (r"\bprisma\b", 0.4),
    "Full-stack web": (r"\bfull[- ]?stack\b", 0.8),
    "Backend": (r"\bback[- ]?end\b", 0.8),
    "Agile / Scrum": (r"\bagile\b|\bscrum\b", 0.4),
    "Data analysis": (r"\bdata analysis\b|\banalytics\b", 0.5),
    "Linux": (r"\blinux\b|\bunix\b", 0.4),
}

SKILLS_GAP = {
    "C++": r"\bc\+\+",
    "Go": r"\bgolang\b|\bgo\b(?= |,|/)(?=.*\b(language|programming|backend|services)\b)",
    "Rust": r"\brust\b",
    "Kubernetes": r"\bkubernetes\b|\bk8s\b",
    "Terraform": r"\bterraform\b",
    "GCP": r"\bgcp\b|\bgoogle cloud\b",
    "Azure": r"\bazure\b",
    "Spark": r"\bspark\b|\bpyspark\b",
    "Kafka": r"\bkafka\b",
    "Airflow": r"\bairflow\b",
    "dbt": r"\bdbt\b",
    "PyTorch": r"\bpytorch\b|\btorch\b",
    "TensorFlow": r"\btensorflow\b|\bkeras\b",
    "CUDA": r"\bcuda\b",
    "Scala": r"\bscala\b",
    "C#": r"\bc#|\.net\b",
    "Swift": r"\bswift\b",
    "Kotlin": r"\bkotlin\b",
    "Ruby": r"\bruby\b|\brails\b",
    "PHP": r"\bphp\b",
    "MATLAB": r"\bmatlab\b",
    "R": r"(?<![\w/])r(?![\w/&])(?= |,|\))(?=.*\b(statistic|programming|language)\b)",
    "Tableau": r"\btableau\b",
    "Excel": r"\bexcel\b",
    "GraphQL": r"\bgraphql\b",
    "Redis": r"\bredis\b",
    "MySQL": r"\bmysql\b",
    "NoSQL": r"\bnosql\b|\bmongodb\b|\bdynamodb\b|\bcassandra\b",
    "Hadoop": r"\bhadoop\b",
    "Figma": r"\bfigma\b",
}

# ---------------------------------------------------------------------------
# Default preferences (overridden by config/prefs from the page).
# ---------------------------------------------------------------------------

DEFAULT_PREFS = {
    # Relative interest per role family, 0..1.
    "familyWeights": {
        # Product and SWE are the top priorities in this example.
        "pm": 1.0,
        "product_eng": 1.0,
        "swe": 1.0,
        "swe_ai": 0.9,
        "data_eng": 0.75,
        "research": 0.6,
        "data_sci": 0.6,
        "security": 0.5,
        "qa": 0.4,
        "quant": 0.45,
        "other": 0.25,
        "hardware": 0.0,
        "business": 0.0,
    },
    # Ordered location preferences; first match wins. `match` is a
    # case-insensitive substring tested against each listed location.
    "locations": [
        {"match": "Portland", "weight": 1.0},
        {"match": "Beaverton", "weight": 1.0},
        {"match": "Hillsboro", "weight": 1.0},
        {"match": "San Francisco", "weight": 0.95},
        {"match": "Palo Alto", "weight": 0.92},
        {"match": "Mountain View", "weight": 0.92},
        {"match": "San Jose", "weight": 0.88},
        {"match": "Menlo Park", "weight": 0.92},
        {"match": "Sunnyvale", "weight": 0.9},
        {"match": "Santa Clara", "weight": 0.88},
        {"match": "Cupertino", "weight": 0.9},
        {"match": "Bay Area", "weight": 0.92},
        {"match": "New York", "weight": 0.88},
        {"match": "NYC", "weight": 0.88},
        {"match": "Los Angeles", "weight": 0.8},
        {"match": "Austin", "weight": 0.7},
        {"match": "Boston", "weight": 0.7},
    ],
    "remoteWeight": 0.85,
    "otherUSWeight": 0.5,
    "intlWeight": 0.05,
    "companyBoost": [],
    "companyBlock": [],
    "keywordBoost": [],
    "keywordBlock": [],
    "unknownCompany": 0.4,
    "defenseCompany": 0.45,
    "maxAgeDays": 30,
    "picksPerDay": 25,
    "moreCount": 75,
    "perCompanyCap": 2,
    "offSeasonWeight": 0.4,
    "penalizeClearance": True,
    "requireIntern": True,
    # Tracker page settings (read by the page, carried here so one doc holds
    # every preference).
    "weeklyGoal": 15,
    "reapplyRules": [{"company": "Databricks", "max": 1, "days": 30}, {"company": "Salesforce", "max": 3, "days": 365}],
    "ghostDays": 21,
    "followUpDays": 7,
}

# Score component weights (sum to 100). Shown on every card as the breakdown.
WEIGHTS = {
    "role": 25,
    "company": 25,
    "fresh": 15,
    "skills": 15,
    "location": 10,
    "fit": 10,
}
