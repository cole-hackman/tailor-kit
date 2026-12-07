import { RefreshCw, CheckCircle2, AlertTriangle, XCircle } from 'lucide-react'
import { useApp } from '../store/appStore'
import type { KeywordHit } from '../../shared/types'

export default function AtsPanel() {
  const { atsReport, analyzeAts, jobDescription } = useApp()

  const score = atsReport?.score ?? 0
  const color =
    score >= 75 ? 'var(--green)' : score >= 50 ? 'var(--yellow)' : 'var(--red)'

  return (
    <div className="scroll" style={{ padding: 14 }}>
      {!jobDescription.trim() ? (
        <div className="empty" style={{ padding: 20 }}>
          Paste a job description above and press Analyze to see your ATS match.
        </div>
      ) : !atsReport ? (
        <div className="empty" style={{ padding: 20 }}>
          <button className="btn primary" onClick={() => void analyzeAts()}>
            <RefreshCw size={14} /> Analyze match
          </button>
        </div>
      ) : (
        <>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16, marginBottom: 16 }}>
            <Gauge score={score} color={color} />
            <div>
              <div style={{ fontSize: 13, fontWeight: 600 }}>ATS Match Score</div>
              <div className="muted" style={{ fontSize: 12 }}>
                {atsReport.matchedKeywords.length} of{' '}
                {atsReport.matchedKeywords.length + atsReport.missingKeywords.length}{' '}
                keywords matched
              </div>
              <div className="faint" style={{ fontSize: 11, marginTop: 2 }}>
                {atsReport.wordCount} words
              </div>
            </div>
            <button
              className="btn ghost sm"
              style={{ marginLeft: 'auto' }}
              onClick={() => void analyzeAts()}
              title="Re-analyze"
            >
              <RefreshCw size={13} />
            </button>
          </div>

          {atsReport.suggestions.length > 0 && (
            <div className="card" style={{ marginBottom: 14, padding: 12 }}>
              <div className="label" style={{ marginBottom: 8 }}>Suggestions</div>
              {atsReport.suggestions.map((s, i) => (
                <div key={i} style={{ fontSize: 12, marginBottom: 6, lineHeight: 1.45 }}>
                  • {s}
                </div>
              ))}
            </div>
          )}

          {/* Structural ATS checks — independent of the job description */}
          <div className="card" style={{ marginBottom: 14, padding: 12 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
              <span className="label" style={{ margin: 0 }}>ATS formatting</span>
              <span
                className={`chip ${atsReport.formatScore >= 85 ? 'green' : atsReport.formatScore >= 60 ? 'yellow' : 'red'}`}
              >
                {atsReport.formatScore}/100
              </span>
            </div>
            {atsReport.formatChecks.map((c) => (
              <div key={c.id} style={{ display: 'flex', gap: 8, alignItems: 'flex-start', marginBottom: 6 }}>
                <span style={{ flexShrink: 0, marginTop: 1 }}>
                  {c.status === 'pass' ? (
                    <CheckCircle2 size={13} color="var(--green)" />
                  ) : c.status === 'warn' ? (
                    <AlertTriangle size={13} color="var(--yellow)" />
                  ) : (
                    <XCircle size={13} color="var(--red)" />
                  )}
                </span>
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontSize: 12, fontWeight: 500 }}>{c.label}</div>
                  <div className="faint" style={{ fontSize: 11, lineHeight: 1.4 }}>{c.detail}</div>
                </div>
              </div>
            ))}
          </div>

          {/* Near-misses — cheapest keyword wins */}
          {atsReport.nearMisses.length > 0 && (
            <div className="card" style={{ marginBottom: 14, padding: 12 }}>
              <div className="label" style={{ marginBottom: 8 }}>
                Near-misses ({atsReport.nearMisses.length})
              </div>
              <div className="faint" style={{ fontSize: 11, marginBottom: 8 }}>
                You use a close variant — switching to the JD's exact wording is the
                cheapest match you can make.
              </div>
              {atsReport.nearMisses.map((n, i) => (
                <div key={i} style={{ fontSize: 12, marginBottom: 4 }}>
                  <span style={{ color: 'var(--yellow)' }}>{n.resumeTerm}</span>
                  {' → '}
                  <span style={{ color: 'var(--green)' }}>{n.jobTerm}</span>
                </div>
              ))}
            </div>
          )}

          {/* Bullet quality */}
          {atsReport.bulletFindings.length > 0 && (
            <div className="card" style={{ marginBottom: 14, padding: 12 }}>
              <div className="label" style={{ marginBottom: 8 }}>
                Bullet quality ({atsReport.bulletFindings.length} to improve)
              </div>
              {atsReport.bulletFindings.slice(0, 8).map((b, i) => (
                <div key={i} style={{ marginBottom: 10 }}>
                  <div style={{ fontSize: 11.5, lineHeight: 1.45, marginBottom: 3 }}>
                    {b.text.length > 130 ? b.text.slice(0, 130) + '…' : b.text}
                  </div>
                  <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap', marginBottom: 3 }}>
                    {b.issues.map((iss) => (
                      <span key={iss} className="chip yellow" style={{ fontSize: 10 }}>
                        {iss === 'weak-opener' ? 'passive opener' : iss === 'no-metric' ? 'no metric' : 'too long'}
                      </span>
                    ))}
                  </div>
                  <div className="faint" style={{ fontSize: 11, lineHeight: 1.4 }}>
                    → {b.suggestion}
                  </div>
                </div>
              ))}
            </div>
          )}

          <KeywordGroup
            title="Missing keywords"
            hits={atsReport.jobKeywords.filter((k) => !k.inResume)}
            tone="red"
            empty="Nothing missing — great coverage!"
          />
          <KeywordGroup
            title="Matched keywords"
            hits={atsReport.jobKeywords.filter((k) => k.inResume)}
            tone="green"
            empty="No matches yet."
          />
        </>
      )}
    </div>
  )
}

function Gauge({ score, color }: { score: number; color: string }) {
  const r = 26
  const circ = 2 * Math.PI * r
  const offset = circ - (score / 100) * circ
  return (
    <svg width="64" height="64" viewBox="0 0 64 64">
      <circle cx="32" cy="32" r={r} fill="none" stroke="var(--border)" strokeWidth="6" />
      <circle
        cx="32"
        cy="32"
        r={r}
        fill="none"
        stroke={color}
        strokeWidth="6"
        strokeLinecap="round"
        strokeDasharray={circ}
        strokeDashoffset={offset}
        transform="rotate(-90 32 32)"
        style={{ transition: 'stroke-dashoffset 0.5s ease' }}
      />
      <text x="32" y="37" textAnchor="middle" fontSize="16" fontWeight="700" fill="var(--text)">
        {score}
      </text>
    </svg>
  )
}

function KeywordGroup({
  title,
  hits,
  tone,
  empty
}: {
  title: string
  hits: KeywordHit[]
  tone: 'red' | 'green'
  empty: string
}) {
  // Critical keywords first so the highest-leverage gaps are visible.
  const order = { critical: 0, important: 1, standard: 2 } as const
  const sorted = [...hits].sort((a, b) => order[a.tier] - order[b.tier])
  return (
    <div style={{ marginBottom: 14 }}>
      <div className="label" style={{ marginBottom: 8 }}>
        {title} ({hits.length})
      </div>
      {hits.length === 0 ? (
        <div className="faint" style={{ fontSize: 12 }}>{empty}</div>
      ) : (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
          {sorted.map((k) => (
            <span
              key={k.keyword}
              className={`chip ${tone}`}
              title={`${k.tier} · ${k.count > 0 ? `appears ${k.count}x` : 'not in resume'}`}
              style={k.tier === 'critical' ? { fontWeight: 700 } : undefined}
            >
              {k.tier === 'critical' && '★ '}
              {k.keyword}
              {k.count > 1 && <span style={{ opacity: 0.7 }}> ×{k.count}</span>}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}
