import { X } from 'lucide-react'
import { useApp } from '../store/appStore'

export default function Toasts() {
  const { toasts, dismissToast } = useApp()
  return (
    <div className="toast-wrap">
      {toasts.map((t) => (
        <div key={t.id} className={`toast ${t.kind === 'info' ? '' : t.kind}`}>
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
            <strong style={{ fontSize: 13 }}>{t.title}</strong>
            <button
              className="btn ghost sm"
              style={{ padding: 2 }}
              onClick={() => dismissToast(t.id)}
            >
              <X size={13} />
            </button>
          </div>
          {t.body && (
            <div className="muted" style={{ fontSize: 12, marginTop: 3, wordBreak: 'break-word' }}>
              {t.body}
            </div>
          )}
        </div>
      ))}
    </div>
  )
}
