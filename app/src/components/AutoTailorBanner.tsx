import { Loader2, Check, AlertTriangle, X, ArrowRight } from 'lucide-react'
import { useApp } from '../store/appStore'

/**
 * Live status for a one-click auto-tailor run kicked off from the browser
 * extension. Sits above the workspace so the run is visible wherever you are.
 */
export default function AutoTailorBanner() {
  const { autoTailor, dismissAutoTailor, openTailoredVersion } = useApp()
  if (!autoTailor) return null

  const { stage, message, result, error } = autoTailor
  const running = stage === 'starting' || stage === 'tailoring' || stage === 'saving'
  const failed = stage === 'error'

  const accent = failed ? 'var(--red)' : stage === 'done' ? 'var(--green)' : 'var(--accent)'
  const delta = result ? result.scoreAfter - result.scoreBefore : 0

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 10,
        padding: '9px 16px',
        borderBottom: '1px solid var(--border)',
        background: 'var(--bg-elev)',
        borderLeft: `3px solid ${accent}`,
        flexShrink: 0
      }}
    >
      {running && <Loader2 size={15} className="spin" style={{ color: accent }} />}
      {stage === 'done' && <Check size={15} style={{ color: accent }} />}
      {failed && <AlertTriangle size={15} style={{ color: accent }} />}

      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontSize: 12.5, fontWeight: 500 }}>{message}</div>
        {error && (
          <div className="faint" style={{ fontSize: 11.5, marginTop: 2 }}>{error}</div>
        )}
      </div>

      {result && (
        <>
          <span
            className={`chip ${delta > 0 ? 'green' : delta < 0 ? 'yellow' : ''}`}
            title="Local ATS keyword match before → after tailoring"
          >
            ATS {result.scoreBefore} → {result.scoreAfter}
            {delta !== 0 && ` (${delta > 0 ? '+' : ''}${delta})`}
          </span>
          <button
            className="btn primary sm"
            onClick={() => openTailoredVersion(result.resumeId, result.versionId)}
          >
            Open draft <ArrowRight size={13} />
          </button>
        </>
      )}

      {!running && (
        <button className="btn ghost sm" onClick={dismissAutoTailor} title="Dismiss">
          <X size={14} />
        </button>
      )}
    </div>
  )
}
