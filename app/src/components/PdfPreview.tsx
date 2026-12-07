import { useEffect, useRef, useState } from 'react'
import { AlertTriangle, Loader2, ZoomIn, ZoomOut } from 'lucide-react'
import { renderPdf } from '../lib/pdf'
import { useApp } from '../store/appStore'

export default function PdfPreview() {
  const { compileResult, compiling } = useApp()
  const [pages, setPages] = useState<string[]>([])
  const [scale, setScale] = useState(1.5)
  const [rendering, setRendering] = useState(false)
  const [showLog, setShowLog] = useState(false)
  const lastPdf = useRef<string>('')

  useEffect(() => {
    let cancelled = false
    async function go() {
      if (compileResult?.ok && compileResult.pdfBase64) {
        if (compileResult.pdfBase64 === lastPdf.current) return
        lastPdf.current = compileResult.pdfBase64
        setRendering(true)
        try {
          const out = await renderPdf(compileResult.pdfBase64, scale)
          if (!cancelled) setPages(out.pages)
        } catch {
          if (!cancelled) setPages([])
        } finally {
          if (!cancelled) setRendering(false)
        }
      }
    }
    void go()
    return () => {
      cancelled = true
    }
  }, [compileResult, scale])

  const errorCount =
    compileResult?.diagnostics.filter((d) => d.severity === 'error').length ?? 0
  const warnCount =
    compileResult?.diagnostics.filter((d) => d.severity === 'warning').length ?? 0

  return (
    <div className="view" style={{ height: '100%', borderRight: '1px solid var(--border)' }}>
      <div className="panel-head">
        <div className="panel-title">
          Preview
          {compiling && <Loader2 size={14} className="spin muted" />}
          {compileResult && !compiling && (
            <span className="faint" style={{ fontSize: 11 }}>
              {compileResult.engineUsed} · {compileResult.durationMs}ms
            </span>
          )}
        </div>
        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          {(errorCount > 0 || warnCount > 0) && (
            <button
              className={`chip ${errorCount ? 'red' : 'yellow'}`}
              onClick={() => setShowLog((s) => !s)}
              style={{ cursor: 'pointer' }}
            >
              <AlertTriangle size={12} />
              {errorCount} err · {warnCount} warn
            </button>
          )}
          <button className="btn ghost sm" onClick={() => setScale((s) => Math.max(0.7, s - 0.2))}>
            <ZoomOut size={14} />
          </button>
          <button className="btn ghost sm" onClick={() => setScale((s) => Math.min(3, s + 0.2))}>
            <ZoomIn size={14} />
          </button>
        </div>
      </div>

      {showLog && compileResult && (
        <div
          className="scroll mono"
          style={{
            maxHeight: 220,
            fontSize: 11,
            padding: 12,
            background: 'var(--bg)',
            borderBottom: '1px solid var(--border)',
            whiteSpace: 'pre-wrap',
            color: 'var(--text-dim)'
          }}
        >
          {compileResult.diagnostics.length ? (
            compileResult.diagnostics.map((d, i) => (
              <div key={i} style={{ color: d.severity === 'error' ? 'var(--red)' : 'var(--yellow)' }}>
                {d.severity === 'error' ? '✗' : '⚠'} {d.line ? `L${d.line}: ` : ''}
                {d.message}
              </div>
            ))
          ) : (
            <span>No diagnostics.</span>
          )}
        </div>
      )}

      <div
        className="scroll"
        style={{
          background: 'var(--bg)',
          padding: 20,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: 16
        }}
      >
        {!compileResult && !compiling && (
          <div className="empty">Compile your resume to see a preview.</div>
        )}
        {compileResult && !compileResult.ok && (
          <div className="empty" style={{ color: 'var(--red)' }}>
            <AlertTriangle size={28} />
            <div style={{ fontWeight: 600 }}>Compilation failed</div>
            <div className="mono" style={{ fontSize: 11, maxWidth: 460, whiteSpace: 'pre-wrap', color: 'var(--text-dim)' }}>
              {compileResult.diagnostics.slice(0, 4).map((d) => d.message).join('\n') ||
                compileResult.log.slice(0, 400)}
            </div>
            <button className="btn sm" onClick={() => setShowLog(true)}>
              View full log
            </button>
          </div>
        )}
        {rendering && <Loader2 size={20} className="spin muted" />}
        {pages.map((src, i) => (
          <img
            key={i}
            src={src}
            alt={`Page ${i + 1}`}
            style={{
              width: '100%',
              maxWidth: 720,
              boxShadow: 'var(--shadow)',
              borderRadius: 4,
              background: '#fff'
            }}
          />
        ))}
      </div>
    </div>
  )
}
