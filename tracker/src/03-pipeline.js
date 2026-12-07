/* ===================== Pipeline ===================== */
function PipelineView() {
  const conn = useStore((s) => s.conn);
  const apps = useStore((s) => s.apps);
  const appsLoaded = useStore((s) => s.appsLoaded);
  const prefs = useStore((s) => s.prefs);
  const [mode, setMode] = useState(() => local.get("pipeMode", "board"));
  const [q, setQ] = useState("");
  const [showClosed, setShowClosed] = useState(() => local.get("showClosed", false));
  const setM = (m) => { setMode(m); local.set("pipeMode", m); };

  const list = useMemo(() => {
    let rows = Object.values(apps);
    if (q) { const s = q.toLowerCase(); rows = rows.filter((a) => `${a.company} ${a.title} ${a.location} ${(a.tags || []).join(" ")} ${a.notes}`.toLowerCase().includes(s)); }
    return rows;
  }, [apps, q]);
  const open = list.filter((a) => STAGE[a.status] && STAGE[a.status].open);
  const closed = list.filter((a) => !STAGE[a.status] || !STAGE[a.status].open);

  return html`<div className="page" style=${{ maxWidth: "none" }}>
    <div className="view-head">
      <div>
        <h1>${plural(open.filter((a) => a.status !== "saved").length, "active application")}</h1>
        <div className="sub">${open.filter((a) => a.status === "saved").length} saved to apply · ${Object.values(apps).filter((a) => a.appliedAt).length} applied so far · ${closed.length} closed</div>
      </div>
      <div className="row">
        <label className="toolbar" style=${{ margin: 0 }}><span className="search" style=${{ width: 240 }}><${Icon} name="search" />
          <input id="pipe-search" className="input" placeholder="Search applications" aria-label="Search applications" value=${q} onInput=${(e) => setQ(e.target.value)} /></span></label>
        <div className="seg" role="group" aria-label="View">
          <button aria-pressed=${mode === "board"} onClick=${() => setM("board")}>Board</button>
          <button aria-pressed=${mode === "table"} onClick=${() => setM("table")}>Table</button>
        </div>
        <button className="btn primary" onClick=${() => store.set({ modal: { kind: "add" } })}><${Icon} name="plus" />Add application</button>
      </div>
    </div>
    <${ConnNotice} />
    ${conn === "ready" && appsLoaded && Object.keys(apps).length === 0 ? html`<${Empty} title="No applications yet"
        action=${html`<div className="row"><button className="btn primary" onClick=${() => store.set({ modal: { kind: "add" } })}>Add your first application</button>
          <a className="btn" href="#tune">Import from Resume Studio</a><a className="btn" href="#today">Browse today's picks</a></div>`}>
        Log roles here as you apply. Use “I applied” on a daily pick, paste a job posting, or import the applications you already track in LaTeX Resume Studio.
      <//>`
    : mode === "board" ? html`<${Board} open=${open} closed=${closed} showClosed=${showClosed} setShowClosed=${(v) => { setShowClosed(v); local.set("showClosed", v); }} prefs=${prefs} />`
    : html`<${AppTable} rows=${list} prefs=${prefs} />`}
  </div>`;
}

function Board({ open, closed, showClosed, setShowClosed, prefs }) {
  const [over, setOver] = useState(null);
  const cols = showClosed ? [...BOARD_COLS, "closed"] : BOARD_COLS;
  const byCol = (k) => (k === "closed" ? closed : open.filter((a) => a.status === k))
    .sort((a, b) => (k === "saved" ? (b.feedScore || 0) - (a.feedScore || 0) : lastActivity(b) - lastActivity(a)));
  const onDrop = async (e, k) => {
    e.preventDefault(); setOver(null);
    const id = e.dataTransfer.getData("text/app-id");
    const app = store.get().apps[id];
    if (!app || k === "closed" || app.status === k) return;
    await saveApp(withStatus(app, k));
    toast(`${app.company} → ${STAGE[k].label}`, null, { label: "Undo", run: () => saveApp({ ...app }) });
  };
  return html`<div>
    <div className="spread" style=${{ marginBottom: 8 }}>
      <span className="small muted">Drag a card to change its stage, or open it for details.</span>
      <label className="toggle"><input id="show-closed" type="checkbox" checked=${showClosed} onChange=${() => setShowClosed(!showClosed)} />Show closed (${closed.length})</label>
    </div>
    <div className="board">
      ${cols.map((k) => {
        const items = byCol(k);
        const st = STAGE[k];
        return html`<section key=${k} className=${cx("col", over === k && "drop")}
            onDragOver=${(e) => { if (k !== "closed") { e.preventDefault(); setOver(k); } }}
            onDragLeave=${() => setOver(null)} onDrop=${(e) => onDrop(e, k)} aria-label=${st ? st.label : "Closed"}>
          <div className="col-h"><b>${st ? st.label : "Closed"}</b><span className="mono small muted">${items.length}</span></div>
          <div className="col-b">
            ${items.length === 0 && html`<div className="small muted" style=${{ padding: "6px 4px" }}>${k === "saved" ? "Roles you plan to apply to." : k === "applied" ? "Submitted, waiting to hear back." : "Nothing here yet."}</div>`}
            ${items.map((a) => html`<${BoardCard} key=${a.id} a=${a} prefs=${prefs} />`)}
          </div>
        </section>`;
      })}
    </div>
  </div>`;
}

function BoardCard({ a, prefs }) {
  const nextIv = (a.interviews || []).filter((i) => i.at > now()).sort((x, y) => x.at - y.at)[0];
  const fu = followUpDue(a, prefs);
  const ghost = isLikelyGhosted(a, prefs);
  const due = a.nextAction && a.nextAction.due;
  const dis = daysInStage(a);
  return html`<button className="card" draggable="true" onDragStart=${(e) => { e.dataTransfer.setData("text/app-id", a.id); e.dataTransfer.effectAllowed = "move"; }}
      onClick=${() => store.set({ drawer: a.id })}>
    <span className="co">${a.company}</span>
    <span className="ti">${a.title}</span>
    <span className="ft">
      ${!STAGE[a.status].open && html`<${StageBadge} status=${a.status} />`}
      ${a.feedScore ? html`<span className="mono" title="Score when it was picked">${Math.round(a.feedScore)}</span>` : null}
      ${a.referral && html`<span>Referral</span>`}
      ${nextIv && html`<span className="due">${a.status === "oa" ? "Due" : "Interview"} ${fmtDate(nextIv.at, { weekday: "short", month: "short", day: "numeric" })}</span>`}
      ${due && html`<span className=${due < now() ? "late" : "due"}>${untilLabel(due)}</span>`}
      ${fu != null && !ghost && html`<span className="due">Follow up</span>`}
      ${ghost && html`<span>Quiet ${daysSince(lastActivity(a))}d</span>`}
      ${dis != null && STAGE[a.status].open && html`<span>${dis <= 0 ? "today" : dis + "d in stage"}</span>`}
    </span>
  </button>`;
}

function AppTable({ rows, prefs }) {
  const [sort, setSort] = useState(() => local.get("tableSort", { k: "updated", dir: -1 }));
  const [filter, setFilter] = useState("all");
  const setS = (k) => { const n = { k, dir: sort.k === k ? -sort.dir : -1 }; setSort(n); local.set("tableSort", n); };
  const val = (a) => ({ company: a.company.toLowerCase(), title: a.title.toLowerCase(), status: STAGE[a.status] ? STAGE[a.status].rank : -2, applied: a.appliedAt || 0, updated: lastActivity(a), score: a.feedScore || 0 }[sort.k]);
  let r = rows;
  if (filter === "open") r = r.filter((a) => STAGE[a.status].open);
  if (filter === "closed") r = r.filter((a) => !STAGE[a.status].open);
  if (filter === "attention") r = r.filter((a) => followUpDue(a, prefs) != null || isLikelyGhosted(a, prefs) || (a.nextAction && a.nextAction.due && a.nextAction.due < now() + DAY));
  r = [...r].sort((a, b) => (val(a) > val(b) ? 1 : val(a) < val(b) ? -1 : 0) * sort.dir);
  const H = ({ k, children, right }) => html`<th className=${right ? "r" : ""}><button onClick=${() => setS(k)}>${children}${sort.k === k ? (sort.dir > 0 ? " ↑" : " ↓") : ""}</button></th>`;
  return html`<div>
    <div className="row" style=${{ marginBottom: 8 }}>
      <div className="seg" role="group" aria-label="Filter">${[["all", "All"], ["open", "Open"], ["attention", "Needs attention"], ["closed", "Closed"]].map(([k, l]) => html`<button key=${k} aria-pressed=${filter === k} onClick=${() => setFilter(k)}>${l}</button>`)}</div>
      <span className="small muted">${plural(r.length, "row")}</span>
    </div>
    <div className="tablewrap"><table className="t">
      <thead><tr><${H} k="company">Company<//><${H} k="title">Role<//><${H} k="status">Stage<//><${H} k="applied">Applied<//><${H} k="updated">Last activity<//><${H} k="score" right=${true}>Score<//><th>Resume</th></tr></thead>
      <tbody>${r.map((a) => html`<tr key=${a.id} className="click" onClick=${() => store.set({ drawer: a.id })}>
        <td>${a.company}${a.referral ? html` <span className="faint">· referral</span>` : ""}</td>
        <td className="clip">${a.title}</td>
        <td><${StageBadge} status=${a.status} /></td>
        <td className="mono muted">${a.appliedAt ? fmtDate(a.appliedAt) : "—"}</td>
        <td className="mono muted">${ago(lastActivity(a))}</td>
        <td className="r mono">${a.feedScore ? Math.round(a.feedScore) : ""}</td>
        <td className="muted">${resumeLabel(a.resume)}</td>
      </tr>`)}</tbody>
    </table></div>
  </div>`;
}

/* ---------- detail drawer ---------- */
function Drawer() {
  const id = useStore((s) => s.drawer);
  const app = useStore((s) => (s.drawer ? s.apps[s.drawer] : null));
  const close = useCallback(() => store.set({ drawer: null }), []);
  useEffect(() => {
    const k = (e) => { if (e.key === "Escape" && !store.get().modal) close(); };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [close]);
  if (!id) return null;
  if (!app) return html`<${Fragment}><div className="scrim" onClick=${close}></div><aside className="drawer"><div className="drawer-b">This application was deleted. <button className="btn" onClick=${close}>Close</button></div></aside><//>`;
  return html`<${Fragment}><div className="scrim" onClick=${close}></div><${AppDetail} key=${app.id} app=${app} close=${close} /><//>`;
}

function AppTailor({ app }) {
  const req = useStore((s) => s.requests[requestId(app)]);
  if (req) return html`<${TailorStatus} req=${req} onRetry=${() => queueTailor(app, true)} />`;
  if (app.status !== "saved" || app.resume === "tailored") return null;
  return html`<div className="row tight"><button className="btn sm tailor-btn" onClick=${() => queueTailor(app, true)}>Tailor a resume</button>
    <span className="small muted">Queues it for /tailor on your Mac</span></div>`;
}

function AppDetail({ app, close }) {
  const [draft, setDraft] = useState(app);
  const [dirty, setDirty] = useState(false);
  const [confirmDel, setConfirmDel] = useState(false);
  useEffect(() => { if (!dirty) setDraft(app); }, [app]);
  const patch = (p) => { setDraft((d) => ({ ...d, ...p })); setDirty(true); };
  const save = async () => { await saveApp({ ...draft, furthest: furthestOf(draft) }); setDirty(false); toast("Saved"); };
  const move = async (status) => {
    const base = dirty ? draft : app;
    const next = withStatus(base, status);
    setDraft(next); setDirty(false);
    await saveApp(next);
  };
  const addEvent = async (ev) => {
    const base = dirty ? draft : app;
    const next = { ...base, events: [...(base.events || []), { at: now(), ...ev }].slice(-200) };
    setDraft(next); setDirty(false);
    await saveApp(next);
  };
  const [note, setNote] = useState("");
  const [ivAt, setIvAt] = useState("");
  const [ivKind, setIvKind] = useState("Technical");
  const evs = [...(app.events || [])].reverse();
  const iv = [...(draft.interviews || [])].sort((a, b) => a.at - b.at);

  return html`<aside className="drawer" role="dialog" aria-modal="true" aria-label=${`${app.company} application`}>
    <div className="drawer-h">
      <div className="spread">
        <div className="co">${app.company} · ${app.source === "feed" ? `from daily picks${app.feedDate ? ", " + app.feedDate : ""}` : app.source === "import" ? "imported" : "added manually"}</div>
        <div className="row tight">
          ${dirty && html`<button className="btn primary sm" onClick=${save}>Save changes</button>`}
          <button className="btn ghost icon" onClick=${close} aria-label="Close"><${Icon} name="x" /></button>
        </div>
      </div>
      <div>
        <h2 style=${{ fontSize: 18 }}>${app.title}</h2>
      </div>
      <${AppTailor} app=${app} />
      <div className="stepper" role="group" aria-label="Stage">
        ${BOARD_COLS.map((k) => {
          const st = STAGE[k];
          const furthest = STAGE[app.furthest || furthestOf(app)].rank;
          const cls = app.status === k ? "cur" : st.rank <= furthest && STAGE[app.status].open ? "past" : "";
          return html`<button key=${k} className=${cls} onClick=${() => move(k)}>${st.short}</button>`;
        })}
        <span className="sep"></span>
        ${CLOSED.map((k) => html`<button key=${k} className=${app.status === k ? "cur" : ""} onClick=${() => move(k)}>${STAGE[k].short}</button>`)}
      </div>
    </div>
    <div className="drawer-b">
      <div className="row">
        ${app.url && html`<a className="btn" href=${app.url} target="_blank" rel="noopener noreferrer">Posting <${Icon} name="external" size="sm" /></a>`}
        <button className="btn" onClick=${() => store.set({ modal: { kind: "ai", task: "followup", appId: app.id } })}>Draft follow-up</button>
        <button className="btn" onClick=${() => store.set({ modal: { kind: "ai", task: "prep", appId: app.id } })}>Interview prep</button>
        <button className="btn" onClick=${() => store.set({ modal: { kind: "ai", task: "thanks", appId: app.id } })}>Thank-you note</button>
      </div>

      <section>
        <h3 style=${{ marginBottom: 8 }}>Next step</h3>
        <div className="grid2">
          <label className="field">What
            <input className="input" value=${(draft.nextAction && draft.nextAction.text) || ""} placeholder="e.g. Finish the HackerRank OA" onInput=${(e) => patch({ nextAction: { ...(draft.nextAction || {}), text: e.target.value } })} /></label>
          <label className="field">Due
            <input className="input" type="date" value=${draft.nextAction && draft.nextAction.due ? localDateKey(draft.nextAction.due) : ""}
              onChange=${(e) => patch({ nextAction: { ...(draft.nextAction || {}), due: e.target.value ? dateFromKey(e.target.value) + 17 * 3600000 : null } })} /></label>
        </div>
        ${draft.nextAction && (draft.nextAction.text || draft.nextAction.due) && html`<button className="btn sm ghost" style=${{ marginTop: 6 }} onClick=${() => patch({ nextAction: null })}>Clear next step</button>`}
      </section>

      <section>
        <h3 style=${{ marginBottom: 8 }}>Details</h3>
        <div className="grid2">
          <label className="field">Company<input className="input" value=${draft.company} onInput=${(e) => patch({ company: e.target.value })} /></label>
          <label className="field">Role<input className="input" value=${draft.title} onInput=${(e) => patch({ title: e.target.value })} /></label>
          <label className="field">Location<input className="input" value=${draft.location || ""} onInput=${(e) => patch({ location: e.target.value })} /></label>
          <label className="field">Posting URL<input className="input" value=${draft.url || ""} onInput=${(e) => patch({ url: e.target.value })} /></label>
          <label className="field">Resume used
            <select className="input" value=${draft.resume || ""} onChange=${(e) => patch({ resume: e.target.value })}>
              <option value="">—</option>${Object.entries(RESUMES).map(([k, v]) => html`<option key=${k} value=${k}>${v}</option>`)}<option value="tailored">Tailored version</option>
              ${draft.resume && !RESUMES[draft.resume] && draft.resume !== "tailored" && html`<option value=${draft.resume}>${resumeLabel(draft.resume)}</option>`}
            </select></label>
          <label className="field">Role family
            <select className="input" value=${draft.family || ""} onChange=${(e) => patch({ family: e.target.value })}>
              <option value="">—</option>${Object.entries(FAMILIES).map(([k, v]) => html`<option key=${k} value=${k}>${v}</option>`)}
            </select></label>
          <label className="field">Pay<input className="input" value=${draft.pay || ""} placeholder="$55/hr" onInput=${(e) => patch({ pay: e.target.value })} /></label>
          <label className="field">Apply by
            <input className="input" type="date" value=${draft.deadline ? localDateKey(draft.deadline) : ""} onChange=${(e) => patch({ deadline: e.target.value ? dateFromKey(e.target.value) + 23 * 3600000 : null })} /></label>
          <label className="field">Applied on
            <input className="input" type="date" value=${draft.appliedAt ? localDateKey(draft.appliedAt) : ""} onChange=${(e) => patch({ appliedAt: e.target.value ? dateFromKey(e.target.value) + 12 * 3600000 : null })} /></label>
          <label className="field">Referral
            <select className="input" value=${draft.referral ? "yes" : "no"} onChange=${(e) => patch({ referral: e.target.value === "yes" })}><option value="no">No</option><option value="yes">Yes</option></select></label>
          <label className="field">Referred by<input className="input" value=${draft.referrer || ""} onInput=${(e) => patch({ referrer: e.target.value })} /></label>
          <label className="field">Excitement
            <select className="input" value=${draft.priority || 2} onChange=${(e) => patch({ priority: Number(e.target.value) })}><option value="3">Dream role</option><option value="2">Interested</option><option value="1">Backup</option></select></label>
          <label className="field">Tags<input className="input" value=${(draft.tags || []).join(", ")} placeholder="comma separated" onInput=${(e) => patch({ tags: e.target.value.split(",").map((t) => t.trim()).filter(Boolean) })} /></label>
        </div>
        <label className="field" style=${{ marginTop: 10 }}>Notes
          <textarea className="input" rows="4" value=${draft.notes || ""} placeholder="Recruiter names, what you emphasized, questions they asked…" onInput=${(e) => patch({ notes: e.target.value })}></textarea></label>
        ${dirty && html`<div className="row" style=${{ marginTop: 8 }}><button className="btn primary" onClick=${save}>Save changes</button><button className="btn ghost" onClick=${() => { setDraft(app); setDirty(false); }}>Discard</button></div>`}
      </section>

      <section>
        <h3 style=${{ marginBottom: 8 }}>Interviews & assessments</h3>
        ${iv.length === 0 && html`<div className="small muted" style=${{ marginBottom: 8 }}>Add OA deadlines and interview times; they show up on the Agenda.</div>`}
        <ul className="list panel" style=${{ marginBottom: 8, display: iv.length ? "block" : "none" }}>
          ${iv.map((x, i) => html`<li key=${i}><div className="grow"><div className="t1">${x.kind}</div><div className="t2">${fmtDateTime(x.at)}${x.with ? " · " + x.with : ""}</div></div>
            <button className="btn sm ghost danger" onClick=${async () => { const next = { ...app, interviews: (app.interviews || []).filter((y) => !(y.at === x.at && y.kind === x.kind)) }; setDraft(next); await saveApp(next); }}>Remove</button></li>`)}
        </ul>
        <div className="row">
          <select className="input" style=${{ width: 150 }} value=${ivKind} onChange=${(e) => setIvKind(e.target.value)}>
            ${["Online assessment", "Recruiter call", "Technical", "Behavioral", "Hiring manager", "Final round", "Other"].map((k) => html`<option key=${k}>${k}</option>`)}
          </select>
          <input className="input" style=${{ width: 210 }} type="datetime-local" value=${ivAt} onChange=${(e) => setIvAt(e.target.value)} />
          <button className="btn" disabled=${!ivAt} onClick=${async () => {
            const at = new Date(ivAt).getTime();
            const base = dirty ? draft : app;
            let next = { ...base, interviews: [...(base.interviews || []), { at, kind: ivKind }] };
            const target = ivKind === "Online assessment" ? "oa" : ivKind === "Recruiter call" ? "screen" : ivKind === "Final round" ? "final" : "interview";
            if (STAGE[next.status].open && STAGE[target].rank > STAGE[next.status].rank) next = withStatus(next, target);
            setDraft(next); setDirty(false); setIvAt("");
            await saveApp(next);
            toast(`${ivKind} added for ${fmtDateTime(at)}`);
          }}>Add</button>
        </div>
      </section>

      <section>
        <h3 style=${{ marginBottom: 8 }}>People</h3>
        <${Contacts} app=${app} onSave=${async (contacts) => { const next = { ...(dirty ? draft : app), contacts }; setDraft(next); setDirty(false); await saveApp(next); }} />
      </section>

      <section>
        <div className="spread" style=${{ marginBottom: 8 }}><h3>Timeline</h3>
          ${app.status === "applied" && html`<button className="btn sm" onClick=${() => addEvent({ type: "followup", text: "Sent a follow-up" })}>Log follow-up sent</button>`}</div>
        <div className="row" style=${{ marginBottom: 10 }}>
          <input className="input" style=${{ flex: 1, minWidth: 180 }} placeholder="Add a note to the timeline" value=${note} onInput=${(e) => setNote(e.target.value)}
            onKeyDown=${(e) => { if (e.key === "Enter" && note.trim()) { addEvent({ type: "note", text: note.trim() }); setNote(""); } }} />
          <button className="btn" disabled=${!note.trim()} onClick=${() => { addEvent({ type: "note", text: note.trim() }); setNote(""); }}>Add note</button>
        </div>
        <ol className="timeline">
          ${evs.map((e, i) => html`<li key=${i}>
            <span className="when">${fmtDate(e.at, { month: "short", day: "numeric", year: new Date(e.at).getFullYear() !== new Date().getFullYear() ? "numeric" : undefined })}</span>
            <span className="what">${e.type === "status" ? html`${e.from ? "Moved to " : "Created as "}${(STAGE[e.status] || {}).label || e.status}` : e.type === "followup" ? "Follow-up sent" : ""}
              ${e.text && html`<div>${e.text}</div>`}</span>
          </li>`)}
        </ol>
      </section>

      ${app.snippet && html`<section><h3 style=${{ marginBottom: 6 }}>From the job description</h3><div className="small" style=${{ color: "var(--fg-2)" }}>${app.snippet}</div></section>`}

      <section className="spread" style=${{ borderTop: "1px solid var(--line)", paddingTop: 14 }}>
        <span className="small muted">Created ${fmtDate(app.createdAt, { month: "short", day: "numeric", year: "numeric" })}</span>
        ${confirmDel ? html`<span className="row tight"><span className="small">Delete for good?</span>
            <button className="btn sm danger" onClick=${async () => { await deleteApp(app.id); close(); toast(`Deleted ${app.company}`); }}>Delete</button>
            <button className="btn sm ghost" onClick=${() => setConfirmDel(false)}>Keep</button></span>`
          : html`<button className="btn sm ghost danger" onClick=${() => setConfirmDel(true)}>Delete application</button>`}
      </section>
    </div>
  </aside>`;
}

function Contacts({ app, onSave }) {
  const [c, setC] = useState({ name: "", role: "", email: "" });
  const list = app.contacts || [];
  return html`<div>
    ${list.length > 0 && html`<ul className="list panel" style=${{ marginBottom: 8 }}>
      ${list.map((p, i) => html`<li key=${i}><div className="grow"><div className="t1">${p.name}</div><div className="t2">${[p.role, p.email].filter(Boolean).join(" · ")}</div></div>
        <span className="row tight">${p.email && html`<button className="btn sm ghost" onClick=${() => copyText(p.email)}>Copy email</button>`}
        <button className="btn sm ghost danger" onClick=${() => onSave(list.filter((_, j) => j !== i))}>Remove</button></span></li>`)}
    </ul>`}
    <div className="row">
      <input className="input" style=${{ width: 150 }} placeholder="Name" value=${c.name} onInput=${(e) => setC({ ...c, name: e.target.value })} />
      <input className="input" style=${{ width: 150 }} placeholder="Recruiter, engineer…" value=${c.role} onInput=${(e) => setC({ ...c, role: e.target.value })} />
      <input className="input" style=${{ width: 180 }} placeholder="Email" value=${c.email} onInput=${(e) => setC({ ...c, email: e.target.value })} />
      <button className="btn" disabled=${!c.name.trim()} onClick=${() => { onSave([...list, { ...c, name: c.name.trim() }]); setC({ name: "", role: "", email: "" }); }}>Add person</button>
    </div>
  </div>`;
}

/* ---------- add application ---------- */
function AddModal({ onClose }) {
  const [f, setF] = useState({ company: "", title: "", url: "", location: "", status: "applied", resume: "", family: "", pay: "", referral: false, notes: "" });
  const [paste, setPaste] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const set = (p) => setF((x) => ({ ...x, ...p }));
  const parse = async () => {
    setErr(""); setBusy(true);
    try {
      const sample = window.claude && (await window.claude.use("sample"));
      if (!sample) { setErr("Claude isn't available in this view. Fill the fields by hand."); return; }
      const out = await sample.json(`Extract fields from this internship posting. Reply with only a JSON object:
{"company": string, "title": string, "location": string, "url": string or "", "pay": string or "", "family": one of ${JSON.stringify(Object.keys(FAMILIES))}, "resume": one of ${JSON.stringify(Object.keys(RESUMES))} (resume_swe for engineering roles, resume_pm for product roles), "deadline": "YYYY-MM-DD" or ""}

Posting:
${paste.slice(0, 12000)}`, { modelTier: "quick" });
      if (!out || typeof out !== "object") throw { message: "unexpected reply" };
      set({ company: out.company || f.company, title: out.title || f.title, location: out.location || "", url: out.url || f.url, pay: out.pay || "", family: FAMILIES[out.family] ? out.family : "", resume: RESUMES[out.resume] ? out.resume : "",
        notes: out.deadline ? `Deadline ${out.deadline}` : f.notes });
    } catch (e) {
      setErr(e && e.code === "not_granted" ? "Claude access was declined for this page." : `Couldn't read that posting (${(e && (e.code || e.message)) || "error"}). Fill the fields by hand.`);
    } finally { setBusy(false); }
  };
  const submit = async (e) => {
    e.preventDefault();
    if (!f.company.trim() || !f.title.trim()) { setErr("Company and role are required."); return; }
    const a = newApp({ ...f, company: f.company.trim(), title: f.title.trim(), source: "manual" });
    await saveApp(a);
    onClose();
    toast(`Added ${a.company}`, null, { label: "Open", run: () => store.set({ drawer: a.id }) });
  };
  return html`<${Modal} title="Add an application" onClose=${onClose}>
    <details>
      <summary>Paste a job posting and let Claude fill this in</summary>
      <div style=${{ display: "grid", gap: 8, marginTop: 8 }}>
        <textarea className="input" rows="5" placeholder="Paste the full posting text, including the URL if you have it" value=${paste} onInput=${(e) => setPaste(e.target.value)}></textarea>
        <div><button className="btn" type="button" disabled=${!paste.trim() || busy} onClick=${parse}>${busy ? "Reading…" : "Fill from posting"}</button></div>
      </div>
    </details>
    <form onSubmit=${submit} style=${{ display: "grid", gap: 10 }}>
      <div className="grid2">
        <label className="field">Company *<input id="add-company" className="input" value=${f.company} onInput=${(e) => set({ company: e.target.value })} autoFocus /></label>
        <label className="field">Role *<input id="add-title" className="input" value=${f.title} onInput=${(e) => set({ title: e.target.value })} /></label>
        <label className="field">Stage<select id="add-status" className="input" value=${f.status} onChange=${(e) => set({ status: e.target.value })}>
          ${STAGES.map((s) => html`<option key=${s.key} value=${s.key}>${s.label}</option>`)}</select></label>
        <label className="field">Location<input id="add-location" className="input" value=${f.location} onInput=${(e) => set({ location: e.target.value })} /></label>
        <label className="field">Posting URL<input id="add-url" className="input" value=${f.url} onInput=${(e) => set({ url: e.target.value })} /></label>
        <label className="field">Resume used<select id="add-resume" className="input" value=${f.resume} onChange=${(e) => set({ resume: e.target.value })}>
          <option value="">—</option>${Object.entries(RESUMES).map(([k, v]) => html`<option key=${k} value=${k}>${v}</option>`)}<option value="tailored">Tailored version</option></select></label>
        <label className="field">Role family<select id="add-family" className="input" value=${f.family} onChange=${(e) => set({ family: e.target.value })}>
          <option value="">—</option>${Object.entries(FAMILIES).map(([k, v]) => html`<option key=${k} value=${k}>${v}</option>`)}</select></label>
        <label className="field">Referral<select id="add-ref" className="input" value=${f.referral ? "yes" : "no"} onChange=${(e) => set({ referral: e.target.value === "yes" })}><option value="no">No</option><option value="yes">Yes</option></select></label>
      </div>
      <label className="field">Notes<textarea id="add-notes" className="input" rows="3" value=${f.notes} onInput=${(e) => set({ notes: e.target.value })}></textarea></label>
      ${err && html`<div className="notice bad">${err}</div>`}
      <div className="row"><button className="btn primary" type="submit">Add application</button><button className="btn ghost" type="button" onClick=${onClose}>Cancel</button></div>
    </form>
  <//>`;
}

/* ---------- Claude helpers ---------- */
function profileText() {
  const p = store.get().profile;
  if (p && p.summary) return p.summary;
  return "Avery Quinn — Example State University, B.S. Computer Science, graduating Jun 2027.";
}
const AI_TASKS = {
  followup: { title: "Follow-up email", build: (a) => `Write a short, specific follow-up email from a student to a recruiter about an internship application. Under 120 words, warm and direct, no clichés like "I hope this email finds you well". Mention one concrete reason the candidate fits, drawn only from the profile below. Return a subject line, a blank line, then the body. Sign off with the candidate's first name from the profile.

Role: ${a.title} at ${a.company}
Applied: ${a.appliedAt ? fmtDate(a.appliedAt, { month: "long", day: "numeric" }) : "recently"} (${daysSince(a.appliedAt) ?? "?"} days ago)
Contact: ${(a.contacts || [])[0] ? a.contacts[0].name + (a.contacts[0].role ? ", " + a.contacts[0].role : "") : "unknown — address the recruiting team"}
Notes: ${a.notes || "none"}
Job description excerpt: ${a.snippet || "not available"}

Candidate profile:
${profileText()}` },
  prep: { title: "Interview prep brief", build: (a) => `Prepare a one-page interview prep brief for this internship interview. Use short headed sections:
1. What this team likely cares about (from the role and company; say when you're inferring)
2. The three stories from the candidate's background to lead with, and which question each answers
3. Technical topics to brush up on, most likely first
4. Likely behavioral questions with a one-line angle for each
5. Four sharp questions to ask the interviewer
Ground every claim about the candidate in the profile below; never invent experience.

Role: ${a.title} at ${a.company}  ·  Stage: ${STAGE[a.status].label}
Upcoming: ${(a.interviews || []).filter((i) => i.at > now()).map((i) => `${i.kind} ${fmtDateTime(i.at)}`).join("; ") || "not scheduled"}
Job description excerpt: ${a.snippet || "not available"}
Notes so far: ${a.notes || "none"}

Candidate profile:
${profileText()}` },
  thanks: { title: "Thank-you note", build: (a) => `Write a brief thank-you email (under 90 words) after an internship interview. Specific, not gushing; leave [bracketed] placeholders for details only the candidate knows, like the interviewer's name and one topic discussed. Sign off with the candidate's first name from the profile.

Role: ${a.title} at ${a.company}
People: ${(a.contacts || []).map((c) => c.name + (c.role ? ` (${c.role})` : "")).join(", ") || "unknown"}
Notes: ${a.notes || "none"}` },
};

function AiModal({ task, appId, onClose }) {
  const app = useStore((s) => s.apps[appId]);
  const [text, setText] = useState("");
  const [state, setState] = useState("idle");
  const [err, setErr] = useState("");
  const ctl = useRef(null);
  const t = AI_TASKS[task];
  const run = async () => {
    setErr(""); setText(""); setState("running");
    ctl.current = new AbortController();
    try {
      const sample = window.claude && (await window.claude.use("sample"));
      if (!sample) { setErr("Claude isn't available in this view."); setState("idle"); return; }
      const r = await sample(t.build(app), { onText: ({ text }) => setText(text), signal: ctl.current.signal, modelTier: task === "prep" ? "default" : "quick", cache: false });
      setText(r.text); setState("done");
    } catch (e) {
      if (e && e.name === "AbortError") { setState("idle"); return; }
      setErr(e && e.code === "not_granted" ? "Claude access was declined for this page." : e && e.code === "rate_limited" ? "Too many requests right now. Try again in a minute." : `Claude couldn't answer (${(e && (e.code || e.message)) || "error"}).`);
      setState("idle");
    }
  };
  useEffect(() => { if (app) run(); return () => ctl.current && ctl.current.abort(); }, []);
  if (!app) return null;
  return html`<${Modal} title=${`${t.title} · ${app.company}`} onClose=${onClose} wide=${task === "prep"}>
    ${err && html`<div className="notice bad">${err}</div>`}
    <div className="ai-out" aria-live="polite">${text || (state === "running" ? "Thinking…" : "")}</div>
    <div className="row">
      <button className="btn primary" disabled=${!text} onClick=${() => copyText(text)}>Copy</button>
      ${task === "followup" && html`<button className="btn" disabled=${state !== "done"} onClick=${async () => {
        const next = { ...app, events: [...(app.events || []), { at: now(), type: "followup", text: "Drafted and sent a follow-up" }] };
        await saveApp(next); toast("Logged the follow-up on the timeline"); onClose();
      }}>I sent it, log it</button>`}
      ${task === "prep" && html`<button className="btn" disabled=${state !== "done"} onClick=${async () => {
        await saveApp({ ...app, notes: (app.notes ? app.notes + "\n\n" : "") + "— Prep brief —\n" + text });
        toast("Saved the brief to notes");
      }}>Save to notes</button>`}
      <button className="btn ghost" disabled=${state === "running"} onClick=${run}>Regenerate</button>
    </div>
  <//>`;
}
