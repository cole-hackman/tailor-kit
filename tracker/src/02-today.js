/* ===================== shared UI ===================== */
function Icon({ name, size, filled }) {
  return html`<svg className=${cx("icon", size === "sm" && "sm", filled && "fill")} viewBox="0 0 24 24" aria-hidden="true"><path d=${ICONS[name]} /></svg>`;
}

function Score({ score }) {
  const v = Math.round(clamp(score || 0, 0, 100));
  return html`<span className=${cx("score", v < 70 && "low")} title=${`Match score ${v} of 100`}>${v}</span>`;
}

function StageBadge({ status }) {
  const s = STAGE[status] || STAGE.saved;
  const tone = ["offer", "accepted"].includes(s.key) ? "win" : s.open ? "open" : "closed";
  return html`<span className=${cx("stage", tone)}><i></i>${s.label}</span>`;
}

function Breakdown({ p }) {
  const b = p.breakdown || {};
  const adj = p.adjustments || [];
  return html`<div style=${{ display: "grid", gap: 8 }}>
    <div className="breakdown" aria-label="Score breakdown">
      ${COMPONENTS.map((c) => html`<div key=${c.key}><span>${c.label}</span><span className="mono">${b[c.key] ?? "–"}</span></div>`)}
    </div>
    ${adj.length > 0 && html`<div className="muted">${adj.map((a) => `${a.label} ${a.points > 0 ? "+" : ""}${a.points}`).join(" · ")}</div>`}
  </div>`;
}

function Toasts() {
  const toasts = useStore((s) => s.toasts);
  return html`<div className="toasts" aria-live="polite">
    ${toasts.map((t) => html`<div key=${t.id} className=${cx("toast", t.kind === "bad" && "bad")}>
      <span>${t.text}</span>
      ${t.action && html`<button onClick=${() => { t.action.run(); store.set((s) => ({ toasts: s.toasts.filter((x) => x.id !== t.id) })); }}>${t.action.label}</button>`}
    </div>`)}
  </div>`;
}

function Modal({ title, onClose, children, wide }) {
  useEffect(() => {
    const k = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return html`<${Fragment}>
    <div className="scrim" onClick=${onClose}></div>
    <div className="modal" role="dialog" aria-modal="true" aria-label=${title} style=${wide ? { width: "min(800px, calc(100% - 24px))" } : null}>
      <div className="modal-h"><h2>${title}</h2><button className="btn ghost icon" onClick=${onClose} aria-label="Close"><${Icon} name="x" /></button></div>
      <div className="modal-b">${children}</div>
    </div>
  <//>`;
}

function Popover({ onClose, children, style }) {
  const ref = useRef(null);
  useEffect(() => {
    const h = (e) => { if (ref.current && !ref.current.contains(e.target)) onClose(); };
    const k = (e) => e.key === "Escape" && onClose();
    setTimeout(() => document.addEventListener("mousedown", h), 0);
    window.addEventListener("keydown", k);
    return () => { document.removeEventListener("mousedown", h); window.removeEventListener("keydown", k); };
  }, [onClose]);
  return html`<div className="menu" role="menu" ref=${ref} style=${style}>${children}</div>`;
}

function Empty({ title, children, action }) {
  return html`<div className="empty"><b>${title}</b><div>${children}</div>${action || null}</div>`;
}

function ConnNotice() {
  const conn = useStore((s) => s.conn);
  if (conn === "absent") return html`<div className="notice" style=${{ marginBottom: 16 }}>
    <span>Your tracker data isn't available in this view. Open the page in claude.ai while signed in to load your feed and applications.</span></div>`;
  if (conn === "slow") return html`<div className="notice" style=${{ marginBottom: 16 }}><span>Still connecting to your data. It may be out of date until the connection returns.</span></div>`;
  if (conn === "error") return html`<div className="notice bad" style=${{ marginBottom: 16 }}><span>Access to this tracker's data ended for this view.</span></div>`;
  return null;
}

/* ===================== Today ===================== */
function useTodayFilters() {
  const [f, setF] = useState(() => local.get("todayFilters", { fam: "all", newOnly: false, hideFlagged: false, q: "", sort: "score" }));
  const update = (patch) => setF((cur) => { const n = { ...cur, ...patch }; local.set("todayFilters", n); return n; });
  return [f, update];
}

function TodayView() {
  const conn = useStore((s) => s.conn);
  const index = useStore((s) => s.index);
  const indexLoaded = useStore((s) => s.indexLoaded);
  const feedDate = useStore((s) => s.feedDate);
  const feed = useStore((s) => (s.feedDate ? s.feeds[s.feedDate] : undefined));
  const feedLoading = useStore((s) => s.feedLoading);
  const apps = useStore((s) => s.apps);
  const triage = useStore((s) => s.triage);
  const runs = useStore((s) => s.runs);
  const [f, setF] = useTodayFilters();
  const [openId, setOpenId] = useState(null);

  const picks = feed ? feed.picks || [] : [];
  const visible = useMemo(() => {
    let rows = picks.filter((p) => !(triage[p.id] && triage[p.id].action === "skip"));
    if (f.fam !== "all") rows = rows.filter((p) => p.family === f.fam);
    if (f.newOnly) rows = rows.filter((p) => p.isNew);
    if (f.hideFlagged) rows = rows.filter((p) => !(p.flags || []).length);
    if (f.q) { const q = f.q.toLowerCase(); rows = rows.filter((p) => (p.company + " " + p.title + " " + (p.locations || []).join(" ")).toLowerCase().includes(q)); }
    if (f.sort === "posted") rows = [...rows].sort((a, b) => (b.postedAt || 0) - (a.postedAt || 0));
    return rows;
  }, [picks, triage, f]);
  const skipped = picks.filter((p) => triage[p.id] && triage[p.id].action === "skip");
  const fams = useMemo(() => { const c = {}; picks.forEach((p) => { c[p.family] = (c[p.family] || 0) + 1; }); return Object.entries(c).sort((a, b) => b[1] - a[1]); }, [picks]);
  const trackedToday = picks.filter((p) => findAppForPick(apps, p)).length;
  const isToday = feedDate === localDateKey();
  const dates = (index && index.dates) || [];

  if (conn === "absent" || conn === "error") return html`<div className="page"><${TodayHead} /><${ConnNotice} /><${FeedEmpty} kind="absent" /></div>`;
  if (!indexLoaded || (feedDate && feed === undefined && feedLoading)) return html`<div className="page"><${TodayHead} /><${ConnNotice} /><div className="boot">Loading today's ranked roles…</div></div>`;
  if (!index || !feed) return html`<div className="page"><${TodayHead} /><${FeedEmpty} kind="none" /></div>`;

  const st = feed.stats || {};
  const newCount = picks.filter((p) => p.isNew).length;
  return html`<div className="page">
    <${TodayHead} feed=${feed} dates=${dates} feedDate=${feedDate}
      summary=${`${picks.length} picks, ${newCount} new, ${trackedToday} tracked · ranked from ${(st.candidates || 0).toLocaleString()} open roles`} />
    ${runs[localDateKey()] && runs[localDateKey()].ok === false && html`<div className="notice bad" style=${{ marginBottom: 16 }}>
      <span>This morning's ranking run failed (${runs[localDateKey()].error || "unknown error"}). Showing the last good ranking.</span></div>`}
    ${!isToday && feedDate === (index && index.latest) && html`<div className="notice" style=${{ marginBottom: 16 }}>
      <span>Today's ranking hasn't landed yet. It runs every morning around 5:15 AM Pacific; showing ${fmtDate(dateFromKey(feedDate), { weekday: "long", month: "short", day: "numeric" })}.</span></div>`}
    <div className="today">
      <div style=${{ minWidth: 0 }}>
        <div className="toolbar" role="toolbar" aria-label="Filter picks">
          <label className="search"><${Icon} name="search" />
            <input id="today-search" className="input" placeholder="Search company, role, city" aria-label="Search picks" value=${f.q} onInput=${(e) => setF({ q: e.target.value })} /></label>
          <select id="today-family" className="input" aria-label="Role family" value=${f.fam} onChange=${(e) => setF({ fam: e.target.value })}>
            <option value="all">All roles (${picks.length})</option>
            ${fams.map(([k, n]) => html`<option key=${k} value=${k}>${FAMILIES[k] || k} (${n})</option>`)}
          </select>
          <label className="toggle"><input id="today-new" type="checkbox" checked=${f.newOnly} onChange=${() => setF({ newOnly: !f.newOnly })} />New only</label>
          <label className="toggle"><input id="today-flagged" type="checkbox" checked=${f.hideFlagged} onChange=${() => setF({ hideFlagged: !f.hideFlagged })} />Hide flagged</label>
          <span className="grow"></span>
          <select id="today-sort" className="input" aria-label="Sort" value=${f.sort} onChange=${(e) => setF({ sort: e.target.value })}>
            <option value="score">Best match</option><option value="posted">Newest</option>
          </select>
        </div>
        ${feed.alerts && feed.alerts.length > 0 && html`<details className="alerts">
          <summary>${plural(feed.alerts.length, "saved role needs", "saved roles need")} a look: aging or closed postings</summary>
          ${feed.alerts.map((a, i) => html`<div key=${i} className="spread"><span>${a.text}</span>${apps[a.appId] && html`<button className="btn link sm" onClick=${() => store.set({ drawer: a.appId })}>Open</button>`}</div>`)}
        </details>`}
        ${visible.length === 0 ? html`<div style=${{ marginTop: 12 }}><${Empty} title="Nothing matches these filters">Clear a filter to see the rest of today's ${picks.length} picks.<//></div>` : html`<ul className="picks">
          ${visible.map((p) => html`<${PickCard} key=${p.id} p=${p} app=${findAppForPick(apps, p)} tri=${triage[p.id]} open=${openId === p.id} onToggle=${() => setOpenId(openId === p.id ? null : p.id)} />`)}
        </ul>`}
        ${skipped.length > 0 && html`<details className="skipped">
          <summary>${plural(skipped.length, "skipped role")} today</summary>
          <ul>${skipped.map((p) => html`<li key=${p.id}><span>${p.company} · ${p.title} <span className="faint">${(SKIP_REASONS.find((r) => r.key === triage[p.id].reason) || {}).label || "skipped"}</span></span>
            <button className="btn sm ghost" onClick=${() => setTriage(p.id, null)}>Undo</button></li>`)}</ul>
        </details>`}
        <${MoreTable} rows=${feed.more || []} apps=${apps} triage=${triage} />
      </div>
      <${Side} feed=${feed} />
    </div>
  </div>`;
}

function TodayHead({ feed, dates, feedDate, summary }) {
  const d = feedDate ? dateFromKey(feedDate) : now();
  return html`<div className="view-head">
    <div>
      <h1>${fmtDate(d, { weekday: "long", month: "long", day: "numeric" })}</h1>
      <div className="sub">${summary || "Summer 2027 picks, ranked against your resumes and what you've skipped or applied to."}</div>
    </div>
    ${dates && dates.length > 1 && html`<select id="feed-date" className="input" aria-label="Earlier rankings" style=${{ width: "auto" }} value=${feedDate || ""} onChange=${(e) => selectFeed(e.target.value)}>
      ${dates.map((x) => html`<option key=${x} value=${x}>${fmtDate(dateFromKey(x), { weekday: "short", month: "short", day: "numeric" })}${x === localDateKey() ? " (today)" : ""}</option>`)}
    </select>`}
  </div>`;
}

function FeedEmpty({ kind }) {
  return html`<${Empty} title=${kind === "absent" ? "Your daily picks appear here" : "No ranking has run yet"}>
    ${kind === "absent"
      ? "Each morning a scheduled run pulls every open Summer 2027 internship, reads the job descriptions, and ranks the best 25 for you here."
      : "The daily run writes its first ranking around 5:15 AM Pacific. Until then you can track applications in the Pipeline tab."}
  <//>`;
}

// Tailoring status and result for one request (docs/contracts/desk-requests.md).
function TailorStatus({ req, onRetry }) {
  const st = REQ_STATE[req.state] || { label: req.state };
  const r = req.result || {};
  const checks = Object.entries(r.checks || {});
  const last = (req.log || []).slice(-1)[0];
  return html`<div className="tailor">
    <div className="spread">
      <div className=${"tailor-state " + (st.busy ? "busy" : req.state)}>${st.label}${st.busy && last ? html`<span className="muted"> · ${last.text}</span>` : ""}</div>
      <div className="row tight">
        ${req.state === "queued" && html`<button className="btn sm ghost" onClick=${() => cancelRequest(req.id)}>Cancel</button>`}
        ${!st.busy && html`<button className="btn sm ghost" onClick=${onRetry}>Tailor again</button>`}
      </div>
    </div>
    ${req.error && html`<div className="tailor-err">${req.error}</div>`}
    ${(r.folder || checks.length > 0 || (r.unsupported || []).length > 0 || (r.newWords || []).length > 0) && html`<dl>
      ${r.folder && html`<${Fragment}><dt>Folder</dt><dd className="mono">${r.folder}</dd><//>`}
      ${r.master && html`<${Fragment}><dt>From</dt><dd>${resumeLabel(r.master)}</dd><//>`}
      ${checks.length > 0 && html`<${Fragment}><dt>Checks</dt><dd>${checks.map(([k, v]) => `${k} ${v}`).join(" · ")}</dd><//>`}
      ${(r.reworded || []).length > 0 && html`<${Fragment}><dt>Reworded</dt><dd>${r.reworded.length} bullets (${(r.catalogIds || []).slice(0, 8).join(", ")})</dd><//>`}
      ${(r.unsupported || []).length > 0 && html`<${Fragment}><dt>No supporting bullet</dt><dd>${r.unsupported.join("; ")}</dd><//>`}
      ${(r.newWords || []).length > 0 && html`<${Fragment}><dt>New words to check</dt><dd>${r.newWords.join("; ")}</dd><//>`}
      ${(r.asks || []).length > 0 && html`<${Fragment}><dt>Form asks</dt><dd>${r.asks.join(", ")}</dd><//>`}
    </dl>`}
  </div>`;
}

function PickCard({ p, app, tri, open, onToggle }) {
  const [skipOpen, setSkipOpen] = useState(false);
  const req = useStore((s) => s.requests["q" + p.id] || (app ? s.requests[requestId(app)] : null));
  const canTailor = !req && (!app || (app.status === "saved" && app.resume !== "tailored"));
  const starred = tri && tri.action === "star";
  const track = async (status) => {
    if (app) { await saveApp(withStatus(app, status)); toast(`${p.company} moved to ${STAGE[status].label}`); return; }
    const a = appFromPick(p, status);
    await saveApp(a);
    toast(status === "applied" ? `Logged your application to ${p.company}` : `Saved ${p.company} to your pipeline`, null, { label: "Open", run: () => store.set({ drawer: a.id }) });
  };
  const skip = async (reason) => {
    setSkipOpen(false);
    await setTriage(p.id, { action: "skip", reason, company: p.company, title: p.title, family: p.family, locations: p.locations || [] });
    toast(`Skipped ${p.company}. Tomorrow's ranking will learn from it.`, null, { label: "Undo", run: () => setTriage(p.id, null) });
  };
  const star = () => setTriage(p.id, starred ? null : { action: "star", company: p.company, title: p.title, family: p.family, locations: p.locations || [] });
  const meta = [
    fmtLocations(p.locations) || "Location not listed",
    fmtPay(p.pay),
    resumeLabel(p.resume),
    p.ats && `${ATS_LABEL[p.ats] || p.ats}${p.autofill ? " · autofill" : ""}`,
  ].filter(Boolean);

  return html`<li className="pick" aria-label=${`${p.company}, ${p.title}`}>
    <${Score} score=${p.score} />
    <div className="pick-body">
      <div className="pick-co">
        ${p.isNew && !app && html`<span className="new" title="New today"></span>`}
        <span>${p.company}</span>
        ${app && html`<${StageBadge} status=${app.status} />`}
      </div>
      <div className="pick-title"><a href=${p.url} target="_blank" rel="noopener noreferrer">${p.title}</a></div>
      <div className="pick-meta">${meta.map((m, i) => html`<span key=${i}>${m}</span>`)}${req && html`<span className=${"req " + req.state}>${(REQ_STATE[req.state] || { label: req.state }).label}</span>`}</div>
      ${(p.flags || []).length > 0 && html`<div className="pick-flags">${p.flags.map((r, i) => html`<span key=${i} className="flag"><${Icon} name="alert" size="sm" />${r}</span>`)}</div>`}
    </div>
    <div className="pick-actions">
      <a className="btn ghost sm icon quiet" href=${p.url} target="_blank" rel="noopener noreferrer" aria-label="Open posting" title="Open posting"><${Icon} name="external" /></a>
      <button className="btn ghost sm icon quiet star-btn" aria-pressed=${starred} onClick=${star} aria-label=${starred ? "Unstar" : "Star: rank roles like this higher"} title=${starred ? "Starred" : "Star"}><${Icon} name="star" filled=${starred} /></button>
      ${!app && html`<span style=${{ position: "relative" }}>
        <button className="btn ghost sm" onClick=${() => setSkipOpen(!skipOpen)} aria-expanded=${skipOpen} aria-haspopup="menu">Skip</button>
        ${skipOpen && html`<${Popover} onClose=${() => setSkipOpen(false)}>
          <div className="label">Skip. Why? This tunes tomorrow.</div>
          ${SKIP_REASONS.map((r) => html`<button key=${r.key} role="menuitem" onClick=${() => skip(r.key)}>${r.label}</button>`)}
        <//>`}
      </span>`}
      <button className="btn ghost sm quiet" onClick=${onToggle} aria-expanded=${open}>${open ? "Less" : "Details"}</button>
      ${canTailor && html`<button className="btn sm tailor-btn" onClick=${() => queueTailor(p, false)} title="Queue a tailored resume for this role">Tailor</button>`}
      ${!app && html`<button className="btn primary sm" onClick=${() => track("applied")}>I applied</button>`}
      ${!app && html`<button className="btn sm save" onClick=${() => track("saved")}>Save</button>`}
      ${app && app.status === "saved" && html`<button className="btn primary sm" onClick=${() => track("applied")}>Mark applied</button>`}
      ${app && html`<button className="btn sm" onClick=${() => store.set({ drawer: app.id })}>Open</button>`}
    </div>
    ${open && html`<div className="details">
      ${req && html`<${TailorStatus} req=${req} onRetry=${() => queueTailor(p, false)} />`}
      <${Breakdown} p=${p} />
      <dl>
        ${(p.skillsMatched && p.skillsMatched.length > 0) && html`<${Fragment}><dt>Your skills in the JD</dt><dd>${p.skillsMatched.join(", ")}</dd><//>`}
        ${(p.skillsGap && p.skillsGap.length > 0) && html`<${Fragment}><dt>Not on your resume</dt><dd>${p.skillsGap.join(", ")}</dd><//>`}
        ${(p.sources || []).length > 0 && html`<${Fragment}><dt>Sources</dt><dd>${p.sources.join(", ")}</dd><//>`}
        ${(p.terms || []).length > 0 && html`<${Fragment}><dt>Terms</dt><dd>${p.terms.join(", ")}</dd><//>`}
        ${p.postedAt && html`<${Fragment}><dt>Posted</dt><dd>${ago(p.postedAt * 1000)}</dd><//>`}
      </dl>
      ${p.evidence && p.evidence.grad && html`<div className="evidence">“${p.evidence.grad}”</div>`}
      ${p.snippet ? html`<div className="snip">${p.snippet}${p.snippet.length >= 400 ? "…" : ""}</div>` : !p.jdRead && html`<div className="muted">The job description wasn't readable from this site, so skills were scored as neutral.</div>`}
    </div>`}
  </li>`;
}

function MoreTable({ rows, apps, triage }) {
  const [show, setShow] = useState(() => local.get("moreOpen", false));
  const vis = rows.filter((r) => !(triage[r.id] && triage[r.id].action === "skip"));
  if (!rows.length) return null;
  return html`<section className="section">
    <div className="spread"><h2>Next ${vis.length} in line</h2>
      <button className="btn sm ghost" onClick=${() => { setShow(!show); local.set("moreOpen", !show); }}>${show ? "Hide" : "Show"}</button></div>
    ${show && html`<div className="tablewrap"><table className="t">
      <thead><tr><th className="r">Score</th><th>Company</th><th>Role</th><th>Where</th><th>Posted</th><th></th></tr></thead>
      <tbody>${vis.map((r) => {
        const app = findAppForPick(apps, r);
        return html`<tr key=${r.id}>
          <td className="r mono">${Math.round(r.score)}</td>
          <td>${r.company}</td>
          <td className="clip"><a href=${r.url} target="_blank" rel="noopener noreferrer">${r.title}</a>${r.flags && r.flags.length ? html` <span className="faint">· ${r.flags[0]}</span>` : ""}</td>
          <td className="clip muted">${fmtLocations(r.locations)}</td>
          <td className="muted">${r.postedAt ? ago(r.postedAt * 1000) : ""}</td>
          <td className="r" style=${{ whiteSpace: "nowrap" }}>${app ? html`<${StageBadge} status=${app.status} />` : html`
            <button className="btn sm" onClick=${async () => { const a = appFromPick(r, "saved"); await saveApp(a); toast(`Saved ${r.company}`); }}>Save</button>
            <button className="btn sm ghost" onClick=${() => setTriage(r.id, { action: "skip", reason: "other", company: r.company, title: r.title, family: r.family, locations: r.locations || [] })}>Skip</button>`}</td>
        </tr>`;
      })}</tbody></table></div>`}
  </section>`;
}

function Side({ feed }) {
  const pulse = feed.pulse || {};
  const prefs = useStore((s) => s.prefs);
  const fam = Object.entries(pulse.byFamily7d || {}).filter(([k]) => k !== "business");
  const top = pulse.topHiring7d || [];
  return html`<aside className="side" aria-label="This week">
    <section>
      <h3>New this week</h3>
      <div className="small muted" style=${{ marginBottom: 6 }}>${(pulse.new7d || 0).toLocaleString()} postings, ${pulse.new24h || 0} today</div>
      <ul className="stat-list">${fam.map(([k, v]) => html`<li key=${k} className=${(prefs.familyWeights[k] ?? 0.25) < 0.5 ? "dim" : ""}><span>${FAMILIES[k] || k}</span><span>${v}</span></li>`)}</ul>
    </section>
    ${top.length > 0 && html`<section>
      <h3>Who's posting</h3>
      <div className="small muted" style=${{ marginBottom: 6 }}>Tech roles, last 7 days</div>
      <ul className="stat-list">${top.map((t) => html`<li key=${t.company}><span>${t.company}</span><span>${t.count}</span></li>`)}</ul>
    </section>`}
  </aside>`;
}
