/* ===================== core: constants, utils, store, data ===================== */
const { useState, useEffect, useMemo, useRef, useCallback, useSyncExternalStore, Fragment } = React;
const html = htm.bind(React.createElement);

// The hiring season the Desk tracks. The ranker has its own copy: see
// docs/desk-setup.md "Changing the season".
const SEASON = "Summer 2027";

const STAGES = [
  { key: "saved", label: "Saved", short: "Saved", rank: 0, open: true },
  { key: "applied", label: "Applied", short: "Applied", rank: 1, open: true },
  { key: "oa", label: "Assessment", short: "OA", rank: 2, open: true },
  { key: "oa_submitted", label: "Assessment complete", short: "OA done", rank: 3, open: true },
  { key: "screen", label: "Recruiter screen", short: "Screen", rank: 4, open: true },
  { key: "interview", label: "Interviewing", short: "Interview", rank: 5, open: true },
  { key: "final", label: "Final round", short: "Final", rank: 6, open: true },
  { key: "offer", label: "Offer", short: "Offer", rank: 7, open: true },
  { key: "accepted", label: "Accepted", short: "Accepted", rank: 8, open: false },
  { key: "rejected", label: "Rejected", short: "Rejected", rank: -1, open: false },
  { key: "ghosted", label: "Ghosted", short: "Ghosted", rank: -1, open: false },
  { key: "withdrawn", label: "Withdrawn", short: "Withdrawn", rank: -1, open: false },
];
const STAGE = Object.fromEntries(STAGES.map((s) => [s.key, s]));
const BOARD_COLS = ["saved", "applied", "oa", "oa_submitted", "screen", "interview", "final", "offer"];
const CLOSED = ["accepted", "rejected", "ghosted", "withdrawn"];

const FAMILIES = {
  pm: "Product management", product_eng: "Product engineering", swe: "Software engineering", swe_ai: "AI / ML engineering", data_eng: "Data engineering",
  research: "AI research", data_sci: "Data science", security: "Security", qa: "QA / test", quant: "Quant",
  other: "Other", hardware: "Hardware", business: "Non-engineering",
};
// The two current masters (see STATE.md). Older apps and feeds may name a
// retired master; LEGACY_RESUMES keeps those readable without offering them.
const RESUMES = { resume_swe: "SWE master", resume_pm: "PM master" };
const LEGACY_RESUMES = {
  "swe-genai": "SWE · GenAI (retired)", "swe-general": "SWE · General (retired)", "data-eng": "Data engineering (retired)",
  "pm-ai": "PM · AI (retired)", "research-ai-surp": "Research · AI (retired)", "research-edu-surp": "Research · Education (retired)",
};
const resumeLabel = (k) => RESUMES[k] || LEGACY_RESUMES[k] || (k === "tailored" ? "Tailored" : k || "");
const COMPONENTS = [
  { key: "role", label: "Role fit" },
  { key: "company", label: "Company" },
  { key: "fresh", label: "Freshness" },
  { key: "skills", label: "Skills in JD" },
  { key: "location", label: "Location" },
  { key: "fit", label: "Term & eligibility" },
];
const SKIP_REASONS = [
  { key: "role", label: "Not my kind of role" },
  { key: "company", label: "Not interested in this company" },
  { key: "location", label: "Location doesn't work" },
  { key: "level", label: "Wrong level or eligibility" },
  { key: "pay", label: "Pay too low" },
  { key: "applied-elsewhere", label: "Already applied (outside tracker)" },
  { key: "other", label: "Other" },
];
const ATS_LABEL = { greenhouse: "Greenhouse", ashby: "Ashby", lever: "Lever", workday: "Workday", smartrecruiters: "SmartRecruiters", icims: "iCIMS", oracle: "Oracle", workable: "Workable", jobvite: "Jobvite", eightfold: "Eightfold", successfactors: "SuccessFactors" };

const DEFAULT_PREFS = {
  // Company caps on applications, e.g. { company: "Example Co", max: 1, days: 30 }
  // for one application per 30 days. The Agenda shows when each opens up again.
  reapplyRules: [],
  familyWeights: { pm: 1, product_eng: 1, swe: 1, swe_ai: 0.9, data_eng: 0.75, research: 0.6, data_sci: 0.6, security: 0.5, qa: 0.4, quant: 0.45, other: 0.25, hardware: 0, business: 0 },
  locations: [
    { match: "Portland", weight: 1 }, { match: "Beaverton", weight: 1 }, { match: "Hillsboro", weight: 1 },
    { match: "San Francisco", weight: 0.95 }, { match: "Palo Alto", weight: 0.92 }, { match: "Mountain View", weight: 0.92 },
    { match: "San Jose", weight: 0.88 }, { match: "Menlo Park", weight: 0.92 }, { match: "Sunnyvale", weight: 0.9 },
    { match: "Santa Clara", weight: 0.88 }, { match: "Cupertino", weight: 0.9 }, { match: "Bay Area", weight: 0.92 },
    { match: "New York", weight: 0.88 }, { match: "NYC", weight: 0.88 }, { match: "Los Angeles", weight: 0.8 },
    { match: "Austin", weight: 0.7 }, { match: "Boston", weight: 0.7 },
  ],
  remoteWeight: 0.85, otherUSWeight: 0.5, intlWeight: 0.05,
  companyBoost: [], companyBlock: [], keywordBoost: [], keywordBlock: [],
  unknownCompany: 0.4, defenseCompany: 0.45, maxAgeDays: 30, picksPerDay: 25, moreCount: 75, perCompanyCap: 2,
  offSeasonWeight: 0.4, penalizeClearance: true, workAuth: null,
  weeklyGoal: 15, ghostDays: 21, followUpDays: 7,
};

const DAY = 86400000;
const now = () => Date.now();
const uid = (p = "a") => p + Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const pct = (n, d) => (d ? Math.round((n / d) * 100) : 0);
const plural = (n, w, ws) => `${n} ${n === 1 ? w : ws || w + "s"}`;
const cx = (...a) => a.filter(Boolean).join(" ");

/* Drawn icons on a 24-unit grid, 1.6 stroke (styles.css .icon). */
const ICONS = {
  x: "M6 6l12 12M18 6L6 18",
  star: "M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9 6.8 19.6l1-5.8-4.3-4.1 5.9-.9z",
  external: "M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5",
  more: "M5 12h.01M12 12h.01M19 12h.01",
  alert: "M12 9v4M12 17h.01M10.3 4.2L2.6 17.5A2 2 0 0 0 4.3 20.5h15.4a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0z",
  search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4",
  plus: "M12 5v14M5 12h14",
};

function fmtDate(ms, opts) {
  if (!ms) return "—";
  return new Date(ms).toLocaleDateString(undefined, opts || { month: "short", day: "numeric" });
}
function fmtDateTime(ms) {
  if (!ms) return "—";
  return new Date(ms).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}
function ago(ms) {
  if (!ms) return "";
  const d = Math.floor((now() - ms) / DAY);
  if (d <= 0) { const h = Math.floor((now() - ms) / 3600000); return h <= 0 ? "just now" : `${h}h ago`; }
  if (d === 1) return "yesterday";
  if (d < 30) return `${d}d ago`;
  return fmtDate(ms);
}
function daysSince(ms) { return ms ? Math.floor((now() - ms) / DAY) : null; }
function untilLabel(ms) {
  const d = Math.ceil((ms - now()) / DAY);
  if (d < 0) return `${-d}d overdue`;
  if (d === 0) return "today";
  if (d === 1) return "tomorrow";
  return `in ${d}d`;
}
function localDateKey(ms = now()) {
  const d = new Date(ms);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
function dateFromKey(k) { const [y, m, d] = k.split("-").map(Number); return new Date(y, m - 1, d).getTime(); }
function normCo(s) { return (s || "").toLowerCase().replace(/&/g, " and ").replace(/\(.*?\)/g, " ").replace(/[^a-z0-9]+/g, " ").replace(/\b(inc|llc|ltd|corp|corporation|co|company|technologies|labs?|hq|the)\b/g, " ").replace(/\s+/g, " ").trim(); }
function normTitle(s) { return (s || "").toLowerCase().replace(/\(.*?\)|\[.*?\]/g, " ").replace(/\b(summer|fall|spring|winter)\b\s*20\d\d|\b20\d\d\b/g, " ").replace(/\b(internship|intern|co-op|coop)\b/g, " intern ").replace(/[^a-z0-9+#]+/g, " ").replace(/\s+/g, " ").trim(); }
const STATE_ABBR = { alabama: "AL", alaska: "AK", arizona: "AZ", arkansas: "AR", california: "CA", colorado: "CO", connecticut: "CT", delaware: "DE", florida: "FL", georgia: "GA", hawaii: "HI", idaho: "ID", illinois: "IL", indiana: "IN", iowa: "IA", kansas: "KS", kentucky: "KY", louisiana: "LA", maine: "ME", maryland: "MD", massachusetts: "MA", michigan: "MI", minnesota: "MN", mississippi: "MS", missouri: "MO", montana: "MT", nebraska: "NE", nevada: "NV", "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY", "north carolina": "NC", "north dakota": "ND", ohio: "OH", oklahoma: "OK", oregon: "OR", pennsylvania: "PA", "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", tennessee: "TN", texas: "TX", utah: "UT", vermont: "VT", virginia: "VA", washington: "WA", "west virginia": "WV", wisconsin: "WI", wyoming: "WY", "district of columbia": "DC" };
// One spelling per place: "Portland, Oregon, USA" and "Portland, OR" are the same city.
function fmtLocations(locs, max = 2) {
  const out = [], seen = new Set();
  for (let l of locs || []) {
    l = (l || "").trim().replace(/,?\s*(USA|United States( of America)?|US)$/i, "").trim();
    const us = l.match(/^US,\s*([A-Z]{2}),\s*(.+)$/);
    if (us) l = `${us[2]}, ${us[1]}`;
    l = l.replace(/,\s*([A-Za-z ]+)$/, (m, st) => (STATE_ABBR[st.trim().toLowerCase()] ? ", " + STATE_ABBR[st.trim().toLowerCase()] : m));
    if (/^nyc$/i.test(l)) l = "New York, NY";
    if (/^(in[- ]office|on[- ]?site)$/i.test(l)) continue; // a workplace type, not a place
    const dash = l.match(/^([A-Za-z .]+)-([A-Z]{2})-.+$/); // "Portland-OR-2nd Ave"
    if (dash) l = `${dash[1].trim()}, ${dash[2]}`;
    const rem = l.match(/^(.+?)\s+-\s+remote$/i); // "Arkansas - Remote"
    if (rem) l = `Remote (${STATE_ABBR[rem[1].trim().toLowerCase()] || rem[1].trim()})`;
    if (!l) continue;
    const key = l.split(",")[0].trim().toLowerCase().replace(/^new york city$/, "new york");
    if (seen.has(key)) continue;
    seen.add(key); out.push(l);
  }
  return out.slice(0, max).join(" · ");
}
function fmtPay(pay) {
  if (!pay) return "";
  return pay.replace(/\.00\b/g, "").replace(/\s*(-|–|to)\s*/g, "–").replace(/\s*(per|an?|\/)\s*(hour|hr)\b/gi, "/hr").replace(/\s+/g, " ").trim();
}
function hostOf(u) { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return ""; } }

const local = {
  get(k, d) { try { const v = localStorage.getItem("desk:" + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("desk:" + k, JSON.stringify(v)); } catch {} },
};

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); toast("Copied to clipboard"); return true; }
  catch { toast("Copy didn't work here. Select the text and copy it manually.", "bad"); return false; }
}

/* ---------- tiny store ---------- */
const store = (() => {
  let state = {
    conn: "connecting", // connecting | ready | slow | absent | error
    canWrite: true,
    apps: {}, appsLoaded: false,
    triage: {}, triageLoaded: false,
    prefs: DEFAULT_PREFS, prefsLoaded: false, prefsSaved: null,
    profile: null,
    index: null, indexLoaded: false,
    feeds: {}, feedDate: null, feedLoading: false,
    runs: {},
    requests: {},
    warm: {},
    toasts: [],
    drawer: null, modal: null,
  };
  const subs = new Set();
  return {
    get: () => state,
    set(patch) { state = { ...state, ...(typeof patch === "function" ? patch(state) : patch) }; subs.forEach((f) => f()); },
    sub(f) { subs.add(f); return () => subs.delete(f); },
  };
})();
function useStore(sel) { return useSyncExternalStore(store.sub, () => sel(store.get())); }

function toast(text, kind, action) {
  const id = uid("t");
  store.set((s) => ({ toasts: [...s.toasts, { id, text, kind, action }] }));
  setTimeout(() => store.set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })), action ? 6500 : 3200);
}

/* ---------- data layer ---------- */
const D = { db: null, user: null, unsubFeed: null, writeQ: {} };

function mergePrefs(saved) {
  const p = JSON.parse(JSON.stringify(DEFAULT_PREFS));
  for (const [k, v] of Object.entries(saved || {})) {
    if (k === "familyWeights" && v && typeof v === "object") Object.assign(p.familyWeights, v);
    else if (v !== undefined && k in p) p[k] = v;
  }
  return p;
}

async function connect() {
  const timer = setTimeout(() => { if (store.get().conn === "connecting") store.set({ conn: "slow" }); }, 10000);
  let db = null;
  try { db = window.claude && window.claude.use ? await window.claude.use("db") : null; } catch { db = null; }
  if (!db) { clearTimeout(timer); store.set({ conn: "absent" }); return; }
  D.db = db;
  try { D.user = await window.claude.use("user"); } catch { D.user = null; }
  if (D.user && D.user.can) {
    try { const w = await D.user.can("data.write"); if (w === false) store.set({ canWrite: false }); } catch {}
  }
  const onErr = (what) => (e) => {
    console.warn(what, e);
    if (e && e.code === "revoked") store.set({ conn: "error" });
    else toast(`Couldn't keep ${what} in sync (${(e && e.code) || "error"}). Reload the page to retry.`, "bad");
  };
  const ready = () => { clearTimeout(timer); if (store.get().conn !== "ready") store.set({ conn: "ready" }); };

  db.collection("apps").onSnapshot((snap) => {
    const apps = {};
    snap.docs.forEach((d) => { apps[d.id] = { ...d.data(), id: d.id }; });
    store.set({ apps, appsLoaded: !snap.metadata.fromCache || store.get().appsLoaded });
    if (!snap.metadata.fromCache) ready();
  }, onErr("applications"));

  db.collection("triage").onSnapshot((snap) => {
    const triage = {};
    snap.docs.forEach((d) => { triage[d.id] = d.data(); });
    store.set({ triage, triageLoaded: true });
  }, onErr("skips and stars"));

  db.doc("config/prefs").onSnapshot((snap) => {
    const saved = snap.exists ? snap.data() : null;
    store.set({ prefs: mergePrefs(saved), prefsSaved: saved, prefsLoaded: true });
  }, onErr("preferences"));

  db.doc("secrets/warm").onSnapshot((snap) => store.set({ warm: snap.exists ? snap.data() : {} }), () => {});
  db.doc("config/profile").onSnapshot((snap) => store.set({ profile: snap.exists ? snap.data() : null }), () => {});

  db.doc("state/index").onSnapshot((snap) => {
    const index = snap.exists ? snap.data() : null;
    const s = store.get();
    store.set({ index, indexLoaded: true });
    const want = s.feedDate && index && index.dates && index.dates.includes(s.feedDate) ? s.feedDate : index && index.latest;
    if (want && want !== s.feedDate) selectFeed(want);
    if (!index) ready();
  }, onErr("the daily feed index"));

  db.collection("requests").onSnapshot((snap) => {
    const requests = {};
    snap.docs.forEach((d) => { requests[d.id] = { ...d.data(), id: d.id }; });
    store.set({ requests });
  }, () => {});

  db.collection("runs").orderBy("date", "desc").limit(14).onSnapshot((snap) => {
    const runs = {};
    snap.docs.forEach((d) => { runs[d.id] = d.data(); });
    store.set({ runs });
  }, () => {});
}

function selectFeed(date) {
  if (!D.db || !date) return;
  if (D.unsubFeed) D.unsubFeed();
  store.set({ feedDate: date, feedLoading: !store.get().feeds[date] });
  D.unsubFeed = D.db.doc("feed/" + date).onSnapshot((snap) => {
    store.set((s) => ({ feeds: { ...s.feeds, [date]: snap.exists ? snap.data() : null }, feedLoading: false }));
  }, (e) => { store.set({ feedLoading: false }); toast(`Couldn't load the ${date} feed (${e.code}).`, "bad"); });
}

function queueWrite(path, fn) {
  const prev = D.writeQ[path] || Promise.resolve();
  const next = prev.catch(() => {}).then(fn);
  D.writeQ[path] = next;
  return next.catch((e) => {
    const code = e && e.code;
    if (code === "invalid_argument" && !store.get().canWrite) toast("This copy is read-only for you.", "bad");
    else if (code === "quota_exceeded") toast("The tracker's storage is full. Delete old applications or feeds to make room.", "bad");
    else toast(`Save failed (${code || "error"}). Try again in a moment.`, "bad");
    throw e;
  });
}

function requireDb() {
  if (!D.db) { toast("Your data isn't connected in this view. Open the page in claude.ai while signed in.", "bad"); return false; }
  return true;
}

function cleanForDb(obj) { return JSON.parse(JSON.stringify(obj)); }

async function saveApp(app) {
  if (!requireDb()) return;
  const doc = cleanForDb({ ...app, updatedAt: now() });
  delete doc.id;
  return queueWrite("apps/" + app.id, () => D.db.collection("apps").doc(app.id).set(doc));
}
async function deleteApp(id) {
  if (!requireDb()) return;
  return queueWrite("apps/" + id, () => D.db.collection("apps").doc(id).delete());
}
async function setTriage(jobId, data) {
  if (!requireDb()) return;
  return queueWrite("triage/" + jobId, () => (data ? D.db.collection("triage").doc(jobId).set(cleanForDb({ ...data, at: now() })) : D.db.collection("triage").doc(jobId).delete()));
}
async function savePrefs(prefs) {
  if (!requireDb()) return;
  return queueWrite("config/prefs", () => D.db.doc("config/prefs").set(cleanForDb({ ...prefs, updatedAt: now() })));
}

/* ---------- tailoring requests (docs/contracts/desk-requests.md) ---------- */
const REQ_STATE = {
  queued: { label: "Queued for tailoring", busy: true },
  claimed: { label: "Tailoring", busy: true }, posting: { label: "Saving posting", busy: true },
  planning: { label: "Planning variant", busy: true }, compiling: { label: "Compiling", busy: true },
  filing: { label: "Filing", busy: true },
  ready: { label: "Resume ready" }, needs_review: { label: "Needs your review" },
  blocked: { label: "Not tailored" }, failed: { label: "Tailoring failed" },
};
// A pick and the app saved from it share one request: app.jobId is the pick's id.
function requestId(src) { return "q" + (src.jobId || src.id); }
async function queueTailor(src, fromApp) {
  if (!requireDb()) return;
  const id = requestId(src);
  const doc = cleanForDb({
    contract: "desk-requests/1", kind: "tailor", state: "queued", requestedAt: now(),
    jobId: fromApp ? src.jobId || "" : src.id, appId: fromApp ? src.id : "",
    company: src.company || "", title: src.title || "", url: src.url || "", ats: src.ats || "",
    location: fromApp ? src.location || "" : (src.locations || []).slice(0, 2).join(" · "),
    family: src.family || "", resume: src.resume || "", pay: src.pay || "",
    log: [], result: null, error: "",
  });
  await queueWrite("requests/" + id, () => D.db.collection("requests").doc(id).set(doc));
  toast(`Queued ${src.company} for tailoring. /tailor on your Mac picks it up.`);
}
async function cancelRequest(id) {
  if (!requireDb()) return;
  await queueWrite("requests/" + id, () => D.db.collection("requests").doc(id).delete());
}

/* ---------- application model ---------- */
function furthestOf(app) {
  let best = app.furthest && STAGE[app.furthest] ? STAGE[app.furthest].rank : 0;
  for (const e of app.events || []) if (e.status && STAGE[e.status] && STAGE[e.status].rank > best) best = STAGE[e.status].rank;
  if (STAGE[app.status] && STAGE[app.status].rank > best) best = STAGE[app.status].rank;
  return STAGES.find((s) => s.rank === best).key;
}
function newApp(fields) {
  const t = now();
  const status = fields.status || "saved";
  const app = {
    id: uid("a"), company: "", title: "", url: "", location: "", status, source: "manual",
    notes: "", tags: [], contacts: [], interviews: [], referral: false, referrer: "", pay: "", deadline: null,
    nextAction: null, priority: 2, family: "", resume: "", createdAt: t, updatedAt: t,
    events: [{ at: t, type: "status", status }],
    ...fields,
  };
  if (status !== "saved" && !app.appliedAt) app.appliedAt = t;
  app.furthest = furthestOf(app);
  return app;
}
function withStatus(app, status, note) {
  if (app.status === status) return app;
  const t = now();
  const ev = { at: t, type: "status", status, from: app.status };
  if (note) ev.text = note;
  const next = { ...app, status, events: [...(app.events || []), ev].slice(-200) };
  if (status !== "saved" && !next.appliedAt && status !== "withdrawn") next.appliedAt = t;
  if (STAGE[status].rank >= 2 && !next.firstResponseAt) next.firstResponseAt = t;
  if (status === "rejected" && !next.firstResponseAt) next.firstResponseAt = t;
  if (!STAGE[status].open) next.closedAt = t;
  else delete next.closedAt;
  next.furthest = furthestOf(next);
  return next;
}
function appFromPick(p, status) {
  return newApp({
    company: p.company, title: p.title, url: p.url, location: (p.locations || []).slice(0, 2).join(" · "),
    status, source: "feed", jobId: p.id, feedScore: p.score, feedDate: store.get().feedDate, family: p.family,
    resume: p.resume, ats: p.ats || "", pay: p.pay || "", snippet: p.snippet || "", postedAt: p.postedAt ? p.postedAt * 1000 : null,
    tier: p.tier || "",
  });
}
function findAppForPick(apps, p) {
  const key = normCo(p.company) + "|" + normTitle(p.title);
  for (const a of Object.values(apps)) {
    if (a.jobId === p.id) return a;
    if (normCo(a.company) + "|" + normTitle(a.title) === key) return a;
  }
  return null;
}
function lastActivity(app) {
  const evs = app.events || [];
  return evs.length ? evs[evs.length - 1].at : app.updatedAt || app.createdAt;
}
function daysInStage(app) {
  const evs = (app.events || []).filter((e) => e.type === "status" && e.status === app.status);
  const t = evs.length ? evs[evs.length - 1].at : app.createdAt;
  return daysSince(t);
}
// Follow-ups only after an OA or interview, and at most two per application.
// Nothing here sends anything. A quiet application is the ghost flag's job.
const FOLLOW_UP_MAX = 2;
const FOLLOW_UP_STAGES = ["oa", "oa_submitted", "screen", "interview", "final"];
function followUpDue(app, prefs) {
  if (!FOLLOW_UP_STAGES.includes(app.status)) return null;
  if (app.nextAction && app.nextAction.due) return null;
  if ((app.events || []).filter((e) => e.type === "followup").length >= FOLLOW_UP_MAX) return null;
  if ((app.assessment && ["invited", "started"].includes(app.assessment.status))) return null;
  const d = daysSince(lastActivity(app));
  return d != null && d >= prefs.followUpDays ? d : null;
}
function isLikelyGhosted(app, prefs) {
  if (app.status !== "applied" || !app.appliedAt) return false;
  return daysSince(lastActivity(app)) >= prefs.ghostDays;
}
