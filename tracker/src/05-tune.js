/* ===================== Tune (preferences + data) ===================== */
function TuneView() {
  const prefs = useStore((s) => s.prefs);
  const prefsLoaded = useStore((s) => s.prefsLoaded);
  const runs = useStore((s) => s.runs);
  const [p, setP] = useState(prefs);
  const [dirty, setDirty] = useState(false);
  useEffect(() => { if (!dirty) setP(prefs); }, [prefs]);
  const set = (patch) => { setP((x) => ({ ...x, ...patch })); setDirty(true); };
  const save = async () => { await savePrefs(p); setDirty(false); toast("Saved. Tomorrow morning's ranking will use these."); };
  const famOrder = ["pm", "product_eng", "swe", "swe_ai", "data_eng", "research", "data_sci", "security", "qa", "quant", "other", "hardware", "business"];

  return html`<div className="page">
    <div className="view-head">
      <div><h1>Ranking preferences</h1>
        <div className="sub">The daily run reads these every morning. Skips and stars on picks keep adjusting it on top of what you set here.</div></div>
      <div className="row">
        ${dirty && html`<button className="btn ghost" onClick=${() => { setP(prefs); setDirty(false); }}>Discard</button>`}
        <button className="btn" onClick=${() => { setP(mergePrefs({})); setDirty(true); }}>Reset to defaults</button>
        <button className="btn primary" disabled=${!dirty} onClick=${save}>Save preferences</button>
      </div>
    </div>
    <${ConnNotice} />
    ${!prefsLoaded && store.get().conn === "ready" && html`<div className="boot">Loading preferences…</div>`}
    <div className="tune">
      <div className="panel">
        <div className="panel-h"><h3>Role families</h3><span className="small muted">0 hides a family entirely</span></div>
        <div className="panel-b" style=${{ display: "grid", gap: 8 }}>
          ${famOrder.map((k) => html`<div key=${k} className="slider"><label htmlFor=${"fw-" + k}>${FAMILIES[k]}</label>
            <input id=${"fw-" + k} type="range" min="0" max="1" step="0.05" value=${p.familyWeights[k] ?? 0} onInput=${(e) => set({ familyWeights: { ...p.familyWeights, [k]: Number(e.target.value) } })} />
            <span className="v">${(p.familyWeights[k] ?? 0).toFixed(2)}</span></div>`)}
        </div>
      </div>

      <div className="panel">
        <div className="panel-h"><h3>Locations</h3><span className="small muted">first match wins; text is matched inside each listed location</span></div>
        <div className="panel-b" style=${{ display: "grid", gap: 8 }}>
          ${p.locations.map((l, i) => html`<div key=${i} className="slider" style=${{ gridTemplateColumns: "150px minmax(0,1fr) 42px 28px" }}>
            <input className="input" value=${l.match} aria-label="Location text" onInput=${(e) => { const locs = p.locations.slice(); locs[i] = { ...l, match: e.target.value }; set({ locations: locs }); }} />
            <input type="range" min="0" max="1" step="0.05" value=${l.weight} aria-label=${`${l.match} weight`} onInput=${(e) => { const locs = p.locations.slice(); locs[i] = { ...l, weight: Number(e.target.value) }; set({ locations: locs }); }} />
            <span className="v">${Number(l.weight).toFixed(2)}</span>
            <button className="btn ghost icon sm" aria-label=${`Remove ${l.match}`} onClick=${() => set({ locations: p.locations.filter((_, j) => j !== i) })}><${Icon} name="x" /></button></div>`)}
          <div><button className="btn sm" onClick=${() => set({ locations: [...p.locations, { match: "", weight: 0.8 }] })}>Add location</button></div>
          ${[["remoteWeight", "Remote"], ["otherUSWeight", "Elsewhere in the US"], ["intlWeight", "Outside the US"]].map(([k, l]) => html`<div key=${k} className="slider"><label htmlFor=${"lw-" + k}>${l}</label>
            <input id=${"lw-" + k} type="range" min="0" max="1" step="0.05" value=${p[k]} onInput=${(e) => set({ [k]: Number(e.target.value) })} /><span className="v">${Number(p[k]).toFixed(2)}</span></div>`)}
        </div>
      </div>

      <div className="panel">
        <div className="panel-h"><h3>Companies and keywords</h3></div>
        <div className="panel-b grid2">
          <${ChipList} label="Boost these companies" hint="Adds points and treats them as top tier" values=${p.companyBoost} onChange=${(v) => set({ companyBoost: v })} kind="good" />
          <${ChipList} label="Never show these companies" values=${p.companyBlock} onChange=${(v) => set({ companyBlock: v })} kind="bad" />
          <${ChipList} label="Boost titles containing" hint="e.g. agent, LLM, platform" values=${p.keywordBoost} onChange=${(v) => set({ keywordBoost: v })} kind="good" />
          <${ChipList} label="Hide titles containing" hint="e.g. sales, embedded" values=${p.keywordBlock} onChange=${(v) => set({ keywordBlock: v })} kind="bad" />
        </div>
      </div>

      <div className="panel">
        <div className="panel-h"><h3>Rules</h3></div>
        <div className="panel-b grid3">
          <label className="field">Picks per day<input className="input" type="number" min="5" max="60" value=${p.picksPerDay} onInput=${(e) => set({ picksPerDay: clamp(Number(e.target.value) || 25, 5, 60) })} /></label>
          <label className="field">Max picks per company<input className="input" type="number" min="1" max="10" value=${p.perCompanyCap} onInput=${(e) => set({ perCompanyCap: clamp(Number(e.target.value) || 2, 1, 10) })} /></label>
          <label className="field">Ignore postings older than (days)<input className="input" type="number" min="3" max="120" value=${p.maxAgeDays} onInput=${(e) => set({ maxAgeDays: clamp(Number(e.target.value) || 30, 3, 120) })} /></label>
          <label className="field">Work authorization
            <select className="input" value=${p.workAuth || ""} onChange=${(e) => set({ workAuth: e.target.value || null })}>
              <option value="">Not set (flag only)</option><option value="citizen">US citizen or permanent resident</option><option value="needs-sponsorship">Will need sponsorship</option>
            </select></label>
          <label className="field">Clearance-required roles
            <select className="input" value=${p.penalizeClearance ? "lower" : "neutral"} onChange=${(e) => set({ penalizeClearance: e.target.value === "lower" })}>
              <option value="lower">Rank lower</option><option value="neutral">Treat like any other</option></select></label>
          <div></div>
          ${[["offSeasonWeight", "Off-season terms (fall/winter/spring)"], ["unknownCompany", "Companies I haven't rated"], ["defenseCompany", "Defense contractors"]].map(([k, l]) => html`<label key=${k} className="field">${l}
            <span className="slider" style=${{ gridTemplateColumns: "minmax(0,1fr) 42px" }}><input type="range" min="0" max="1" step="0.05" value=${p[k]} onInput=${(e) => set({ [k]: Number(e.target.value) })} /><span className="v">${Number(p[k]).toFixed(2)}</span></span></label>`)}
        </div>
      </div>

      <div className="panel">
        <div className="panel-h"><h3>Tracker</h3></div>
        <div className="panel-b grid3">
          <label className="field">Weekly application goal<input className="input" type="number" min="1" max="100" value=${p.weeklyGoal} onInput=${(e) => set({ weeklyGoal: clamp(Number(e.target.value) || 15, 1, 100) })} /></label>
          <label className="field">Suggest a follow-up after (days)<input className="input" type="number" min="2" max="30" value=${p.followUpDays} onInput=${(e) => set({ followUpDays: clamp(Number(e.target.value) || 7, 2, 30) })} /></label>
          <label className="field">Call it ghosted after (days)<input className="input" type="number" min="7" max="90" value=${p.ghostDays} onInput=${(e) => set({ ghostDays: clamp(Number(e.target.value) || 21, 7, 90) })} /></label>
        </div>
      </div>

      ${dirty && html`<div className="row"><button className="btn primary" onClick=${save}>Save preferences</button><span className="small muted">Unsaved changes</span></div>`}

      <${DataPanel} />

      <div className="panel">
        <div className="panel-h"><h3>Daily runs</h3><span className="small muted">every morning around 5:15 AM Pacific</span></div>
        ${Object.keys(runs).length === 0 ? html`<div className="panel-b small muted">No runs recorded yet.</div>` : html`<div style=${{ overflowX: "auto" }}><table className="t">
          <thead><tr><th>Date</th><th className="r">Listings</th><th className="r">Candidates</th><th className="r">Picks</th><th className="r">Seconds</th><th className="r">Source errors</th></tr></thead>
          <tbody>${Object.values(runs).sort((a, b) => (a.date < b.date ? 1 : -1)).map((r) => html`<tr key=${r.date}>
            <td className="mono">${r.date}</td><td className="r mono">${Object.values(r.sources || {}).reduce((x, y) => x + y, 0).toLocaleString()}</td>
            <td className="r mono">${(r.candidates || 0).toLocaleString()}</td><td className="r mono">${r.picks}</td><td className="r mono">${r.seconds}</td>
            <td className="r mono">${r.ok === false ? html`<span style=${{ color: "var(--danger)" }} title=${r.error || ""}>Run failed</span>` : r.errors || 0}</td></tr>`)}</tbody></table></div>`}
      </div>
    </div>
  </div>`;
}

function ChipList({ label, hint, values, onChange, kind }) {
  const [v, setV] = useState("");
  const add = () => { const t = v.trim(); if (t && !values.some((x) => x.toLowerCase() === t.toLowerCase())) onChange([...values, t]); setV(""); };
  const id = "cl-" + label.replace(/\W+/g, "-").toLowerCase();
  return html`<div style=${{ display: "grid", gap: 6, minWidth: 0 }}>
    <label className="field" htmlFor=${id}>${label}${hint && html`<span style=${{ fontWeight: 400 }}>${hint}</span>`}</label>
    <div className="chips-edit">
      ${values.map((x) => html`<span key=${x} className="chip-x">${x}<button aria-label=${`Remove ${x}`} onClick=${() => onChange(values.filter((y) => y !== x))}><${Icon} name="x" size="sm" /></button></span>`)}
      <input id=${id} value=${v} placeholder="Type and press Enter" onInput=${(e) => setV(e.target.value)} onKeyDown=${(e) => { if (e.key === "Enter") { e.preventDefault(); add(); } }} onBlur=${add} />
    </div>
  </div>`;
}

/* ---------- import / export ---------- */
const IMPORT_STATUS = { saved: "saved", applied: "applied", phone_screen: "screen", screen: "screen", "phone screen": "screen", oa: "oa", assessment: "oa", "online assessment": "oa", "assessment complete": "oa_submitted", "assessment completed": "oa_submitted", "assessment submitted": "oa_submitted", "oa submitted": "oa_submitted", "oa sent": "oa_submitted",
  interviewing: "interview", interview: "interview", final: "final", "final round": "final", onsite: "final", offer: "offer", accepted: "accepted",
  rejected: "rejected", declined: "rejected", ghosted: "ghosted", "no response": "ghosted", withdrawn: "withdrawn" };

function parseCsv(text) {
  const rows = []; let row = [], cell = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) { if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') q = false; else cell += c; }
    else if (c === '"') q = true;
    else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n" || c === "\r") { if (c === "\r" && text[i + 1] === "\n") i++; row.push(cell); rows.push(row); row = []; cell = ""; }
    else cell += c;
  }
  if (cell || row.length) { row.push(cell); rows.push(row); }
  return rows.filter((r) => r.some((x) => x.trim()));
}
function toMs(v) {
  if (!v) return null;
  if (typeof v === "number") return v < 1e12 ? v * 1000 : v;
  const t = Date.parse(v);
  return isNaN(t) ? null : t;
}
function importRows(text, name) {
  const out = [];
  if (/\.json$/i.test(name) || /^\s*[\[{]/.test(text)) {
    const data = JSON.parse(text);
    const list = Array.isArray(data) ? data : Array.isArray(data.applications) ? data.applications : Array.isArray(data.apps) ? data.apps : [];
    for (const r of list) out.push({ company: r.company, title: r.title, url: r.jobUrl || r.url || "", location: r.location || "", status: IMPORT_STATUS[String(r.status || "").toLowerCase()] || "applied",
      notes: r.notes || "", appliedAt: toMs(r.appliedAt), createdAt: toMs(r.createdAt), pay: r.compensation || r.pay || "", tags: r.tags || [], resume: r.resume && RESUMES[r.resume] ? r.resume : "" });
  } else {
    const rows = parseCsv(text);
    const head = (rows.shift() || []).map((h) => h.trim().toLowerCase());
    const col = (...names) => head.findIndex((h) => names.includes(h));
    const ci = { company: col("company", "employer", "organization"), title: col("title", "role", "position", "job title"), url: col("url", "link", "job url", "posting"),
      status: col("status", "stage"), applied: col("applied", "appliedat", "date applied", "applied on", "date"), location: col("location", "city"), notes: col("notes", "note", "comments") };
    for (const r of rows) {
      const g = (k) => (ci[k] >= 0 ? (r[ci[k]] || "").trim() : "");
      out.push({ company: g("company"), title: g("title"), url: g("url"), location: g("location"), notes: g("notes"),
        status: IMPORT_STATUS[g("status").toLowerCase()] || (g("status") ? "applied" : "applied"), appliedAt: toMs(g("applied")) });
    }
  }
  return out.filter((r) => r.company && r.title);
}

function DataPanel() {
  const apps = useStore((s) => s.apps);
  const [busy, setBusy] = useState("");
  const [preview, setPreview] = useState(null);
  const onFile = async (e) => {
    const file = e.target.files && e.target.files[0];
    e.target.value = "";
    if (!file) return;
    try {
      const rows = importRows(await file.text(), file.name);
      const existing = new Set(Object.values(apps).map((a) => normCo(a.company) + "|" + normTitle(a.title)));
      const fresh = rows.filter((r) => !existing.has(normCo(r.company) + "|" + normTitle(r.title)));
      setPreview({ name: file.name, rows: fresh, dupes: rows.length - fresh.length });
    } catch (err) { toast(`Couldn't read ${file.name}: ${err.message}`, "bad"); }
  };
  const doImport = async () => {
    const rows = preview.rows;
    setPreview(null);
    let i = 0;
    for (const r of rows) {
      i++; setBusy(`Importing ${i} of ${rows.length}…`);
      const t = r.appliedAt || r.createdAt || now();
      const a = newApp({ ...r, source: "import", createdAt: r.createdAt || t });
      a.events = [{ at: t, type: "status", status: a.status, text: "Imported" }];
      if (a.status !== "saved") a.appliedAt = r.appliedAt || t;
      a.furthest = furthestOf(a);
      try { await saveApp(a); } catch { break; }
    }
    setBusy(""); toast(`Imported ${plural(i, "application")}`);
  };
  const save = async (filename, data) => {
    try {
      const dl = window.claude && (await window.claude.use("downloads"));
      if (!dl) { toast("Downloads aren't available in this view.", "bad"); return; }
      await dl.save({ filename, data });
    } catch (e) { if (!(e && e.code === "declined")) toast(`Export failed (${(e && e.code) || "error"}).`, "bad"); }
  };
  const exportCsv = () => {
    const cols = ["company", "title", "status", "furthest", "appliedAt", "location", "url", "resume", "family", "referral", "feedScore", "source", "pay", "notes"];
    const esc = (v) => { const s = v == null ? "" : String(v); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
    const lines = [cols.join(",")].concat(Object.values(apps).map((a) => cols.map((c) => esc(c === "appliedAt" ? (a.appliedAt ? localDateKey(a.appliedAt) : "") : a[c])).join(",")));
    save(`internship-applications-${localDateKey()}.csv`, lines.join("\n"));
  };
  const exportJson = () => save(`internship-desk-${localDateKey()}.json`, JSON.stringify({ exportedAt: new Date().toISOString(), apps: Object.values(apps), triage: store.get().triage, prefs: store.get().prefsSaved }, null, 2));
  return html`<div className="panel">
    <div className="panel-h"><h3>Your data</h3><span className="small muted">${plural(Object.keys(apps).length, "application")} · ${plural(Object.keys(store.get().triage).length, "skip/star", "skips and stars")}</span></div>
    <div className="panel-b" style=${{ display: "grid", gap: 12 }}>
      <div className="small muted">Import the applications you track in LaTeX Resume Studio: its <span className="mono">library.json</span> lives in <span className="mono">~/Library/Application Support/LaTeX Resume Studio/</span>. Any CSV with company, title, status and date columns works too. Duplicates are skipped.</div>
      <div className="row">
        <label className="btn" htmlFor="import-file">Import JSON or CSV…</label>
        <input id="import-file" type="file" accept=".json,.csv,application/json,text/csv" onChange=${onFile} style=${{ position: "absolute", width: 1, height: 1, opacity: 0 }} />
        <button className="btn" onClick=${exportCsv} disabled=${!Object.keys(apps).length}>Export CSV</button>
        <button className="btn" onClick=${exportJson}>Export everything (JSON)</button>
        ${busy && html`<span className="small muted">${busy}</span>`}
      </div>
      ${preview && html`<div className="notice" style=${{ display: "grid", gap: 8 }}>
        <span>${preview.name}: ${plural(preview.rows.length, "new application")} ready${preview.dupes ? `, ${preview.dupes} already tracked` : ""}.</span>
        ${preview.rows.length > 0 && html`<div className="small">${preview.rows.slice(0, 6).map((r) => `${r.company} — ${r.title}`).join(" · ")}${preview.rows.length > 6 ? " …" : ""}</div>`}
        <div className="row"><button className="btn primary sm" disabled=${!preview.rows.length} onClick=${doImport}>Import ${preview.rows.length}</button><button className="btn ghost sm" onClick=${() => setPreview(null)}>Cancel</button></div>
      </div>`}
    </div>
  </div>`;
}

/* ===================== App shell ===================== */
const VIEWS = [
  { key: "today", label: "Today", k: "1", C: TodayView },
  { key: "pipeline", label: "Pipeline", k: "2", C: PipelineView },
  { key: "agenda", label: "Agenda", k: "3", C: AgendaView },
  { key: "outcomes", label: "Outcomes", k: "4", C: OutcomesView },
  { key: "tune", label: "Tune", k: "5", C: TuneView },
];
function useRoute() {
  const get = () => { const h = (location.hash || "").slice(1); return VIEWS.some((v) => v.key === h) ? h : "today"; };
  const [r, setR] = useState(get);
  useEffect(() => { const f = () => { setR(get()); window.scrollTo(0, 0); }; window.addEventListener("hashchange", f); return () => window.removeEventListener("hashchange", f); }, []);
  return r;
}

function App() {
  const route = useRoute();
  const modal = useStore((s) => s.modal);
  const conn = useStore((s) => s.conn);
  const apps = useStore((s) => s.apps);
  const feedNew = useStore((s) => { const f = s.index && s.feeds[s.index.latest]; return f ? (f.picks || []).filter((p) => p.isNew && !s.triage[p.id]).length : 0; });
  const ag = useAgenda();
  const openCount = Object.values(apps).filter((a) => STAGE[a.status] && STAGE[a.status].open && a.status !== "saved").length;

  useEffect(() => {
    const k = (e) => {
      const tag = (e.target.tagName || "").toLowerCase();
      if (["input", "textarea", "select"].includes(tag) || e.metaKey || e.ctrlKey || e.altKey) return;
      const s = store.get();
      if (s.modal || s.drawer) return;
      if (e.key === "n") { e.preventDefault(); store.set({ modal: { kind: "add" } }); }
      else if (e.key === "/") { const el = document.getElementById("today-search") || document.getElementById("pipe-search"); if (el) { e.preventDefault(); el.focus(); } }
      else { const v = VIEWS.find((x) => x.k === e.key); if (v) location.hash = v.key; }
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, []);

  const View = VIEWS.find((v) => v.key === route).C;
  const badge = { today: feedNew || null, pipeline: openCount || null, agenda: ag.attention || null };
  return html`<div className="shell">
    <nav className="rail" aria-label="Views">
      <div className="brand"><b>Internship Desk</b><span>Summer 2027 · Example State '27</span></div>
      <div className="nav">
        ${VIEWS.map((v) => html`<a key=${v.key} href=${"#" + v.key} aria-current=${route === v.key ? "page" : undefined}>
          <span>${v.label}</span>${badge[v.key] ? html`<span className=${cx("count", (v.key === "today" || v.key === "agenda") && "hot")}>${badge[v.key]}</span>` : null}</a>`)}
      </div>
      <div className="rail-foot">
        <span className="conn"><span className=${cx("dot", conn === "ready" ? "ok" : conn === "connecting" || conn === "slow" ? "warn" : "bad")}></span>
          ${conn === "ready" ? "Synced" : conn === "connecting" ? "Connecting…" : conn === "slow" ? "Still connecting" : "Data unavailable"}</span>
        <span className="small muted"><span className="kbd">N</span> add · <span className="kbd">/</span> search · <span className="kbd">1</span>–<span className="kbd">5</span> views</span>
      </div>
    </nav>
    <main className="main" id="main"><${View} /></main>
    <${Drawer} />
    ${modal && modal.kind === "add" && html`<${AddModal} onClose=${() => store.set({ modal: null })} />`}
    ${modal && modal.kind === "ai" && html`<${AiModal} task=${modal.task} appId=${modal.appId} onClose=${() => store.set({ modal: null })} />`}
    <${Toasts} />
  </div>`;
}

ReactDOM.createRoot(document.getElementById("root")).render(html`<${App} />`);
connect();
