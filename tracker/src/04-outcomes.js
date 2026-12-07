/* ===================== Outcomes ===================== */
const rankOf = (a) => STAGE[a.furthest || furthestOf(a)].rank;
function median(xs) { if (!xs.length) return null; const s = [...xs].sort((a, b) => a - b); const m = Math.floor(s.length / 2); return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; }
function weekStart(ms) { const d = new Date(ms); d.setHours(0, 0, 0, 0); const day = (d.getDay() + 6) % 7; return d.getTime() - day * DAY; }

function computeStats(apps) {
  const all = Object.values(apps);
  const applied = all.filter((a) => a.appliedAt);
  const heard = applied.filter((a) => rankOf(a) >= 2 || a.status === "rejected");
  const positive = applied.filter((a) => rankOf(a) >= 2);
  const screened = applied.filter((a) => rankOf(a) >= 4);
  const interviewed = applied.filter((a) => rankOf(a) >= 5);
  const finals = applied.filter((a) => rankOf(a) >= 6);
  const offers = applied.filter((a) => rankOf(a) >= 7);
  const ttfr = applied.filter((a) => a.firstResponseAt && a.firstResponseAt >= a.appliedAt).map((a) => (a.firstResponseAt - a.appliedAt) / DAY);
  const active = all.filter((a) => STAGE[a.status].open && a.status !== "saved");
  return { all, applied, heard, positive, screened, interviewed, finals, offers, ttfr: median(ttfr), active };
}

function groupRates(applied, keyFn, labelFn) {
  const g = {};
  for (const a of applied) { const k = keyFn(a); if (k == null) continue; (g[k] = g[k] || []).push(a); }
  return Object.entries(g).map(([k, list]) => ({
    key: k, label: labelFn ? labelFn(k) : k, n: list.length,
    resp: pct(list.filter((a) => rankOf(a) >= 2).length, list.length),
    intv: pct(list.filter((a) => rankOf(a) >= 5).length, list.length),
    offers: list.filter((a) => rankOf(a) >= 7).length,
  })).sort((a, b) => b.n - a.n);
}

function OutcomesView() {
  const apps = useStore((s) => s.apps);
  const prefs = useStore((s) => s.prefs);
  const S = useMemo(() => computeStats(apps), [apps]);
  const n = S.applied.length;
  const dims = useMemo(() => ([
    { title: "By role family", rows: groupRates(S.applied, (a) => a.family || "unset", (k) => FAMILIES[k] || "Not set") },
    { title: "By resume", rows: groupRates(S.applied, (a) => a.resume || "unset", (k) => (k === "unset" ? "Not set" : resumeLabel(k))) },
    { title: "By how you found it", rows: groupRates(S.applied, (a) => a.source || "manual", (k) => ({ feed: "Daily picks", manual: "Found it yourself", import: "Imported" }[k] || k)) },
    { title: "Referral", rows: groupRates(S.applied, (a) => (a.referral ? "yes" : "no"), (k) => (k === "yes" ? "With a referral" : "Cold apply")) },
    { title: "By score at pick time", rows: groupRates(S.applied, (a) => (!a.feedScore ? "none" : a.feedScore >= 85 ? "85+" : a.feedScore >= 75 ? "75–84" : "<75"), (k) => (k === "none" ? "Not from picks" : `Score ${k}`)) },
    { title: "By company tier", rows: groupRates(S.applied, (a) => a.tier || "?", (k) => ({ S: "Top tier", A: "Strong", B: "Known", D: "Defense", "?": "Unrated" }[k] || k)) },
  ]), [S]);

  if (!Object.keys(apps).length) return html`<div className="page"><${OutcomesHead} /><${ConnNotice} /><${Empty} title="Outcomes show up once you've applied"
    action=${html`<a className="btn primary" href="#today">See today's picks</a>`}>
    Response rates, interview conversion, time to hear back, and which resumes and role families work best for you, all from the applications you log.<//></div>`;

  const funnel = [
    { label: "Applied", v: n },
    { label: "Heard back", v: S.heard.length },
    { label: "Moved forward", v: S.positive.length },
    { label: "Interviewed", v: S.interviewed.length },
    { label: "Final round", v: S.finals.length },
    { label: "Offer", v: S.offers.length },
  ];
  const mix = [
    { k: "Offer", v: S.applied.filter((a) => ["offer", "accepted"].includes(a.status)).length, c: "var(--accent)" },
    { k: "In process", v: S.applied.filter((a) => ["oa", "oa_submitted", "screen", "interview", "final"].includes(a.status)).length, c: "var(--fg)" },
    { k: "Waiting", v: S.applied.filter((a) => a.status === "applied").length, c: "color-mix(in srgb, var(--fg) 22%, var(--bg))" },
    { k: "Rejected", v: S.applied.filter((a) => a.status === "rejected").length, c: "var(--muted)" },
    { k: "Ghosted", v: S.applied.filter((a) => a.status === "ghosted").length, c: "var(--faint)" },
    { k: "Withdrew", v: S.applied.filter((a) => a.status === "withdrawn").length, c: "var(--line)" },
  ];
  return html`<div className="page">
    <${OutcomesHead} />
    <${ConnNotice} />
    <div className="kpis">
      <div className="kpi"><span className="label">Applied</span><span className="v">${n}</span><span className="d">${S.active.length} still active</span></div>
      <div className="kpi"><span className="label">Response rate</span><span className="v">${pct(S.positive.length, n)}%</span><span className="d">${S.positive.length} moved forward</span></div>
      <div className="kpi"><span className="label">Interview rate</span><span className="v">${pct(S.interviewed.length, n)}%</span><span className="d">${S.interviewed.length} reached interviews</span></div>
      <div className="kpi"><span className="label">Offers</span><span className="v">${S.offers.length}</span><span className="d">${S.offers.length ? `1 per ${Math.round(n / S.offers.length)} applied` : "none yet"}</span></div>
      <div className="kpi"><span className="label">Time to hear back</span><span className="v">${S.ttfr == null ? "–" : Math.round(S.ttfr) + "d"}</span><span className="d">median, first response</span></div>
      <div className="kpi"><span className="label">Heard back</span><span className="v">${pct(S.heard.length, n)}%</span><span className="d">incl. rejections</span></div>
    </div>

    <div className="charts">
      <div className="panel chart">
        <div className="panel-h"><h3>Funnel</h3><span className="small muted">furthest stage each application reached</span></div>
        <div className="panel-b funnel">
          ${funnel.map((f, i) => html`<div key=${f.label} className="frow"><span>${f.label}</span>
            <span className="bar"><span style=${{ width: `${n ? (f.v / n) * 100 : 0}%` }}></span></span>
            <span className="v">${f.v} <small>${i ? `${pct(f.v, funnel[i - 1].v)}% of prev` : ""}</small></span></div>`)}
        </div>
      </div>
      <div className="panel chart">
        <div className="panel-h"><h3>Applications per week</h3><span className="small muted">goal ${prefs.weeklyGoal}/week</span></div>
        <div className="panel-b"><${WeeklyChart} apps=${S.applied} goal=${prefs.weeklyGoal} /></div>
      </div>
    </div>

    <div className="panel" style=${{ marginTop: 14 }}>
      <div className="panel-h"><h3>Where every application stands</h3><span className="small muted">${n} applied</span></div>
      <div className="panel-b">
        <div className="mixbar">${mix.map((m) => html`<span key=${m.k} style=${{ width: `${n ? (m.v / n) * 100 : 0}%`, background: m.c }} title=${`${m.k}: ${m.v}`}></span>`)}</div>
        <div className="legend">${mix.map((m) => html`<span key=${m.k}><i style=${{ background: m.c }}></i>${m.k} <span className="mono">${m.v}</span></span>`)}</div>
      </div>
    </div>

    <section className="section">
      <div className="spread"><h2>What's working</h2><span className="small muted">Rows under 5 applications are dimmed; too few to read much into.</span></div>
      <div className="charts" style=${{ marginTop: 0 }}>
        ${dims.filter((d) => d.rows.length > 1).map((d) => html`<div key=${d.title} className="panel">
          <div className="panel-h"><h3>${d.title}</h3></div>
          <div style=${{ overflowX: "auto" }}><table className="t">
            <thead><tr><th>Group</th><th className="r">Applied</th><th>Response</th><th className="r">Interview</th><th className="r">Offers</th></tr></thead>
            <tbody>${d.rows.map((r) => html`<tr key=${r.key} className=${r.n < 5 ? "lowN" : ""}>
              <td>${r.label}</td><td className="r mono">${r.n}</td>
              <td><div className="rate"><span className="track"><span style=${{ width: `${r.resp}%` }}></span></span><span className="v">${r.resp}%</span></div></td>
              <td className="r mono">${r.intv}%</td><td className="r mono">${r.offers}</td></tr>`)}</tbody>
          </table></div>
        </div>`)}
      </div>
      ${dims.some((d) => d.rows.length === 1) && html`<div className="small muted" style=${{ marginTop: 14 }}>Not split yet: ${dims.filter((d) => d.rows.length === 1).map((d) => `${d.title.replace(/^By /, "")} (all ${d.rows[0].label})`).join(", ")}.</div>`}
    </section>
    <${WeeklyReview} S=${S} dims=${dims} />
  </div>`;
}

function OutcomesHead() {
  return html`<div className="view-head"><div><h1>How the search is going</h1>
    <div className="sub">Every number is computed live from the applications in your pipeline.</div></div></div>`;
}

function WeeklyChart({ apps, goal }) {
  const weeks = 12, W = 560, H = 190, pad = { l: 28, r: 8, t: 12, b: 26 };
  const start = weekStart(now()) - (weeks - 1) * 7 * DAY;
  const counts = Array.from({ length: weeks }, (_, i) => apps.filter((a) => a.appliedAt >= start + i * 7 * DAY && a.appliedAt < start + (i + 1) * 7 * DAY).length);
  const max = Math.max(goal || 0, ...counts, 4);
  const top = Math.ceil(max / 2) * 2;
  const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b, bw = iw / weeks;
  const y = (v) => pad.t + ih - (v / top) * ih;
  const ticks = [0, top / 2, top];
  return html`<svg viewBox=${`0 0 ${W} ${H}`} role="img" aria-label="Applications per week, last 12 weeks">
    ${ticks.map((t) => html`<g key=${t}><line x1=${pad.l} x2=${W - pad.r} y1=${y(t)} y2=${y(t)} stroke="var(--line)" />
      <text x=${pad.l - 6} y=${y(t) + 4} textAnchor="end">${t}</text></g>`)}
    ${counts.map((c, i) => {
      const x = pad.l + i * bw + bw * 0.18, w = bw * 0.64, last = i === weeks - 1;
      return html`<g key=${i}>
        <rect x=${x} y=${y(c)} width=${w} height=${Math.max(0, pad.t + ih - y(c))} rx="2" fill=${last ? "var(--accent)" : "var(--fg-2)"} opacity=${c ? 1 : 0} />
        ${c > 0 && html`<text x=${x + w / 2} y=${y(c) - 4} textAnchor="middle">${c}</text>`}
        ${i % 2 === (weeks - 1) % 2 && html`<text x=${x + w / 2} y=${H - 8} textAnchor="middle">${last ? "this wk" : fmtDate(start + i * 7 * DAY)}</text>`}
      </g>`;
    })}
    ${goal > 0 && html`<g><line x1=${pad.l} x2=${W - pad.r} y1=${y(goal)} y2=${y(goal)} stroke="var(--muted)" strokeDasharray="3 4" />
      <text x=${W - pad.r} y=${y(goal) - 5} textAnchor="end" style=${{ fill: "var(--muted)" }}>goal ${goal}</text></g>`}
  </svg>`;
}

function WeeklyReview({ S, dims }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const run = async () => {
    setBusy(true); setErr(""); setText("");
    try {
      const sample = window.claude && (await window.claude.use("sample"));
      if (!sample) { setErr("Claude isn't available in this view."); return; }
      const recent = S.applied.filter((a) => a.appliedAt > now() - 14 * DAY).map((a) => `${a.company} — ${a.title} (${STAGE[a.status].label})`);
      const summary = {
        applied: S.applied.length, movedForward: S.positive.length, interviewed: S.interviewed.length, offers: S.offers.length,
        medianDaysToResponse: S.ttfr, active: S.active.length,
        breakdowns: dims.map((d) => ({ dimension: d.title, rows: d.rows.map((r) => ({ group: r.label, applied: r.n, responseRatePct: r.resp, interviewRatePct: r.intv })) })),
        last14Days: recent.slice(0, 40),
      };
      const r = await sample(`You're coaching a CS undergrad (class of 2027) through a Summer 2027 internship search. Review their numbers and write a short weekly review:
- Two or three observations grounded in the data (cite the numbers; say when a sample is too small to conclude anything).
- Three concrete actions for next week, most important first.
Plain text, under 220 words, no headers beyond "Observations" and "Next week".

Data:
${JSON.stringify(summary)}`, { onText: ({ text }) => setText(text), modelTier: "default", cache: false });
      setText(r.text);
    } catch (e) {
      setErr(e && e.code === "not_granted" ? "Claude access was declined for this page." : `Claude couldn't answer (${(e && (e.code || e.message)) || "error"}).`);
    } finally { setBusy(false); }
  };
  return html`<section className="section">
    <div className="spread"><h2>Weekly review</h2><button className="btn" disabled=${busy || !S.applied.length} onClick=${run}>${busy ? "Reviewing…" : text ? "Review again" : "Ask Claude for a review"}</button></div>
    ${err && html`<div className="notice bad">${err}</div>`}
    ${text ? html`<div className="ai-out">${text}</div>` : !err && html`<div className="small muted">Claude reads the numbers above and suggests what to change next week. Nothing is saved.</div>`}
  </section>`;
}

/* ===================== Agenda ===================== */
const NO_ALERTS = []; // stable empty value for the store selector

// Each rule: at most `max` applications to `company` in any `days`-day window.
function companyLimits(all, rules) {
  return rules.filter((r) => r && r.company).map((r) => {
    const since = now() - r.days * DAY;
    const dates = all.filter((a) => a.appliedAt && a.appliedAt >= since && normCo(a.company) === normCo(r.company)).map((a) => a.appliedAt).sort((x, y) => x - y);
    const full = dates.length >= r.max;
    return { ...r, used: dates.length, full, openAt: full ? dates[dates.length - r.max] + r.days * DAY : null };
  });
}

function useAgenda() {
  const apps = useStore((s) => s.apps);
  const prefs = useStore((s) => s.prefs);
  const requests = useStore((s) => s.requests);
  const alerts = useStore((s) => ((s.index && s.feeds[s.index.latest]) || {}).alerts || NO_ALERTS);
  return useMemo(() => {
    const all = Object.values(apps);
    const upcoming = [];
    for (const a of all) {
      if (!STAGE[a.status].open) continue;
      for (const iv of a.interviews || []) if (iv.at > now() - 3 * 3600000 && iv.at < now() + 21 * DAY) upcoming.push({ at: iv.at, a, label: iv.kind });
      if (a.nextAction && a.nextAction.due && a.nextAction.due < now() + 14 * DAY) upcoming.push({ at: a.nextAction.due, a, label: a.nextAction.text || "Next step", task: true });
      if (a.status === "saved" && a.deadline && a.deadline > now() - DAY && a.deadline < now() + 21 * DAY) upcoming.push({ at: a.deadline, a, label: "Apply by", task: true });
    }
    upcoming.sort((x, y) => x.at - y.at);
    const follow = all.filter((a) => followUpDue(a, prefs) != null && !isLikelyGhosted(a, prefs)).sort((x, y) => (x.appliedAt || 0) - (y.appliedAt || 0));
    const ghosts = all.filter((a) => isLikelyGhosted(a, prefs));
    const stale = all.filter((a) => ["oa_submitted", "screen", "interview", "final"].includes(a.status) && daysInStage(a) >= 10 && !(a.nextAction && a.nextAction.due) && !(a.interviews || []).some((i) => i.at > now()));
    // Tailored and filed (desk_sync tags it), or a Tailor request came back ready.
    const isReady = (a) => (a.tags || []).includes("ready-to-submit") || (requests[requestId(a)] && requests[requestId(a)].state === "ready");
    const closedIds = new Set(alerts.filter((x) => x.kind === "closed").map((x) => x.appId));
    const limits = companyLimits(all, prefs.reapplyRules || []);
    const ready = all.filter((a) => a.status === "saved" && isReady(a)).map((a) => ({
      a, closed: closedIds.has(a.id) || (a.queue && a.queue.live === "expired"), limit: limits.find((l) => l.full && normCo(l.company) === normCo(a.company)),
    })).sort((x, y) => (y.closed - x.closed) || ((x.a.deadline || Infinity) - (y.a.deadline || Infinity)) || (x.a.createdAt - y.a.createdAt));
    const saved = all.filter((a) => a.status === "saved" && !isReady(a)).sort((x, y) => (y.priority || 2) - (x.priority || 2) || (y.feedScore || 0) - (x.feedScore || 0));
    const oaOpen = (a) => !a.assessment || ["invited", "started"].includes(a.assessment.status);
    const oaDue = (a) => oaDueOf(a) || Infinity;
    const oas = all.filter((a) => a.status === "oa" && oaOpen(a) && !(a.interviews || []).some((i) => i.at > now())).sort((x, y) => (oaDue(x) - oaDue(y)) || (daysInStage(y) - daysInStage(x)));
    const attention = upcoming.filter((u) => u.at < now() + 2 * DAY).length + follow.length + ghosts.length + stale.length + ready.filter((r) => r.closed).length + oas.length;
    return { upcoming, follow, ghosts, stale, saved, ready, oas, limits, attention, all };
  }, [apps, prefs, requests, alerts]);
}

function AgendaView() {
  const prefs = useStore((s) => s.prefs);
  const feed = useStore((s) => (s.index ? s.feeds[s.index.latest] : null));
  const ag = useAgenda();
  const applied = ag.all.filter((a) => a.appliedAt);
  const wk = applied.filter((a) => a.appliedAt >= weekStart(now())).length;
  const days = Array.from({ length: 28 }, (_, i) => { const d0 = new Date(); d0.setHours(0, 0, 0, 0); const t = d0.getTime() - (27 - i) * DAY; return { t, n: applied.filter((a) => a.appliedAt >= t && a.appliedAt < t + DAY).length }; });
  let streak = 0;
  for (let i = days.length - 1; i >= 0; i--) { if (days[i].n > 0) streak++; else if (i === days.length - 1) continue; else break; }
  const untracked = feed ? (feed.picks || []).filter((p) => p.isNew && !findAppForPick(store.get().apps, p) && !store.get().triage[p.id]).length : 0;

  return html`<div className="page">
    <div className="view-head"><div><h1>${ag.attention ? plural(ag.attention, "thing needs", "things need") + " you" : "You're caught up"}</h1>
      <div className="sub">Resumes ready to send, OAs, interviews, deadlines, follow-ups, and applications that have gone quiet.</div></div></div>
    <${ConnNotice} />
    <div className="panel" style=${{ marginBottom: 14 }}>
      <div className="panel-b goal">
        <div style=${{ display: "grid", gap: 2, minWidth: 150 }}>
          <span className="label">This week</span>
          <span className="v">${wk}<span className="muted" style=${{ fontSize: 15 }}> / ${prefs.weeklyGoal}</span></span>
          <span className="small muted">${wk >= prefs.weeklyGoal ? "Goal met" : `${prefs.weeklyGoal - wk} to go`}${streak > 1 ? ` · ${streak}-day streak` : ""}</span>
        </div>
        <div style=${{ minWidth: 0 }}>
          <div className="days" style=${{ gridTemplateColumns: "repeat(28, minmax(0, 1fr))" }} role="img" aria-label="Applications per day, last 28 days">
            ${days.map((d, i) => html`<span key=${i} className=${cx(d.n >= 3 ? "l3" : d.n === 2 ? "l2" : d.n === 1 ? "l1" : "", i === days.length - 1 && "today")} title=${`${fmtDate(d.t, { weekday: "short", month: "short", day: "numeric" })}: ${d.n}`}></span>`)}
          </div>
          <div className="spread small muted" style=${{ marginTop: 4 }}><span>4 weeks ago</span><span>${untracked ? html`<a href="#today">${untracked} new picks today</a>` : "today"}</span></div>
        </div>
      </div>
    </div>
    <div className="agenda">
      <${AgendaList} title="Ready to submit" note="Tailored and filed, oldest first" empty="Nothing waiting. Tailor a pick to fill this." items=${ag.ready.map(({ a, closed, limit }) => ({
        key: a.id, a, warn: closed, t1: `${a.company} · ${a.title}`,
        t2: [closed ? "Posting closed" : "", limit ? `${limit.company} limit: opens ${fmtDate(limit.openAt, { month: "short", day: "numeric" })}` : "",
          a.deadline ? `apply by ${fmtDate(a.deadline, { month: "short", day: "numeric" })}` : "", ...queueLine(a), warmLine(a), `filed ${ago(a.createdAt)}`].filter(Boolean).join(" · "),
        act: html`<span className="row tight">${a.url && html`<a className="btn sm" href=${a.url} target="_blank" rel="noopener noreferrer">Open <${Icon} name="external" size="sm" /></a>`}
          <button className="btn sm" title="Logs it here. /outcome records it in tracker.csv." onClick=${() => saveApp(withStatus(a, "applied"))}>Submitted</button></span>` }))} />
      <${AgendaList} title="OAs to finish" note="Soonest due first" empty="No open online assessments." items=${ag.oas.map((a) => ({
        key: a.id, a, hot: oaDueOf(a) ? oaDueOf(a) < now() + 2 * DAY : daysInStage(a) >= 5, t1: `${a.company} · ${a.title}`, t2: oaLine(a),
        act: html`<button className="btn sm" onClick=${() => store.set({ drawer: a.id })}>${oaDueOf(a) ? "Details" : "Add due date"}</button>` }))} />
      <${AgendaList} title="Coming up" empty="No interviews or deadlines in the next three weeks." items=${ag.upcoming.map((u) => ({
        key: u.a.id + u.at + u.label, a: u.a, t1: `${u.a.company} · ${u.label}`, t2: `${fmtDateTime(u.at)} · ${untilLabel(u.at)}`, hot: u.at < now() + DAY,
        act: html`<button className="btn sm" onClick=${() => store.set({ modal: { kind: "ai", task: "prep", appId: u.a.id } })}>Prep</button>` }))} />
      <${AgendaList} title="Follow up" note=${`Quiet ${prefs.followUpDays}+ days after an OA or interview`} empty="No follow-ups due." items=${ag.follow.map((a) => ({
        key: a.id, a, t1: `${a.company} · ${a.title}`, t2: `${STAGE[a.status].label}, last activity ${ago(lastActivity(a))}`,
        act: html`<span className="row tight"><button className="btn sm" onClick=${() => store.set({ modal: { kind: "ai", task: "followup", appId: a.id } })}>Draft</button>
          <button className="btn sm ghost" onClick=${() => saveApp({ ...a, events: [...(a.events || []), { at: now(), type: "followup", text: "Sent a follow-up" }] })}>Mark sent</button></span>` }))} />
      <${AgendaList} title="Apply next" note="Saved, not tailored yet, best first" empty="Nothing saved. Use Save on a pick." items=${ag.saved.slice(0, 12).map((a) => ({
        key: a.id, a, t1: `${a.company} · ${a.title}`, t2: [a.feedScore ? `Score ${Math.round(a.feedScore)}` : "", a.postedAt ? `posted ${ago(a.postedAt)}` : `saved ${ago(a.createdAt)}`, a.resume ? `use ${resumeLabel(a.resume)}` : ""].filter(Boolean).join(" · "),
        act: html`<span className="row tight">${a.url && html`<a className="btn sm" href=${a.url} target="_blank" rel="noopener noreferrer">Open <${Icon} name="external" size="sm" /></a>`}
          ${store.get().requests[requestId(a)] ? html`<span className="small muted">${(REQ_STATE[store.get().requests[requestId(a)].state] || {}).label}</span>`
            : html`<button className="btn sm" onClick=${() => queueTailor(a, true)}>Tailor</button>`}
          <button className="btn sm primary" onClick=${() => saveApp(withStatus(a, "applied"))}>Applied</button></span>` }))} />
      <${AgendaList} title="Gone quiet" note=${`No activity in ${prefs.ghostDays}+ days`} empty="Nothing has gone quiet." items=${[...ag.ghosts, ...ag.stale].map((a) => ({
        key: a.id, a, t1: `${a.company} · ${a.title}`, t2: `${STAGE[a.status].label} · last activity ${ago(lastActivity(a))}`,
        act: a.status === "applied" ? html`<button className="btn sm" onClick=${() => saveApp(withStatus(a, "ghosted"))}>Mark ghosted</button>`
          : html`<button className="btn sm" onClick=${() => store.set({ modal: { kind: "ai", task: "followup", appId: a.id } })}>Check in</button>` }))} />
    </div>
    ${ag.limits.length > 0 && html`<section className="section"><h2 style=${{ marginBottom: 8 }}>Company limits</h2>
      <div className="panel"><ul className="list">${ag.limits.map((l) => html`<li key=${l.company}><div className="grow" style=${{ cursor: "default" }}>
        <div className=${cx("t1", l.used > l.max && "warn")}>${l.company}: ${l.used} of ${l.max} in ${l.days === 365 ? "12 months" : l.days + " days"}</div>
        <div className="t2">${l.full ? `Next application opens ${fmtDate(l.openAt, { weekday: "short", month: "short", day: "numeric" })}` : `${l.max - l.used} left`}</div></div></li>`)}</ul></div></section>`}
    ${feed && feed.alerts && feed.alerts.length > 0 && html`<section className="section"><h2 style=${{ marginBottom: 8 }}>From this morning's run</h2>
      <div className="panel"><ul className="list">${feed.alerts.map((x, i) => html`<li key=${i}><span>${x.text}</span>${store.get().apps[x.appId] && html`<button className="btn sm" onClick=${() => store.set({ drawer: x.appId })}>Open</button>`}</li>`)}</ul></div></section>`}
  </div>`;
}

function queueLine(a) {
  const q = a.queue;
  if (!q) return [];
  const ats = { greenhouse: "Greenhouse", ashby: "Ashby", lever: "Lever", workday: "Workday", icims: "iCIMS", oracle: "Oracle", smartrecruiters: "SmartRecruiters", amazon: "Amazon", other: "Other site" }[q.ats] || "";
  return [ats, q.packet !== "none" ? `packet ${q.packet}` : "", q.live === "expired" ? "" : q.blocker, `Next: ${q.next}`];
}
function warmLine(a) {
  const w = (store.get().warm || {})[a.company];
  const n = w && w.people ? w.people.length : 0;
  return n ? `Warm path: ${n} ${n === 1 ? "person" : "people"} you know` : "";
}
function oaDueOf(a) { return (a.assessment && a.assessment.due) || null; }
function oaLine(a) {
  const x = a.assessment || {};
  const due = oaDueOf(a);
  const left = due ? (due < now() ? "past due" : `due ${untilLabel(due)}`) : "no due date on file";
  const age = `invited ${daysInStage(a) <= 0 ? "today" : `${daysInStage(a)}d ago`}`;
  return [left, x.platform, x.timeLimit, age].filter(Boolean).join(" · ");
}

function AgendaList({ title, note, items, empty }) {
  return html`<div className="panel">
    <div className="panel-h"><h3>${title}</h3>${note && html`<span className="small muted">${note}</span>`}<span className="mono small muted">${items.length}</span></div>
    ${items.length === 0 ? html`<div className="panel-b small muted">${empty}</div>` : html`<ul className="list">
      ${items.map((it) => html`<li key=${it.key}>
        <button className="grow" onClick=${() => store.set({ drawer: it.a.id })}>
          <div className=${cx("t1", it.hot && "hot", it.warn && "warn")}>${it.t1}</div><div className="t2">${it.t2}</div></button>
        ${it.act}
      </li>`)}
    </ul>`}
  </div>`;
}
