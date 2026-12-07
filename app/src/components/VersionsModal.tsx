import { useEffect, useState } from 'react'
import { RotateCcw, GitCompare, Trash2, Save } from 'lucide-react'
import Modal from './Modal'
import { useApp } from '../store/appStore'
import { diffLines } from '../lib/diff'
import type { ResumeVersion } from '../../shared/types'

export default function VersionsModal({
  resumeId,
  onClose
}: {
  resumeId: string
  onClose: () => void
}) {
  const { editorContent, setEditorContent, saveActive, compileNow, autoCompile, pushToast } =
    useApp()
  const [versions, setVersions] = useState<ResumeVersion[]>([])
  const [diffId, setDiffId] = useState<string | null>(null)
  const [label, setLabel] = useState('')

  const load = async () => setVersions(await window.api.listVersions(resumeId))
  useEffect(() => {
    void load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resumeId])

  const snapshot = async () => {
    await window.api.saveVersion(resumeId, editorContent, label.trim() || 'Manual snapshot')
    setLabel('')
    await load()
    pushToast({ kind: 'green', title: 'Snapshot saved' })
  }

  const restore = (v: ResumeVersion) => {
    setEditorContent(v.content)
    void saveActive()
    if (autoCompile) void compileNow()
    pushToast({ kind: 'green', title: 'Restored version', body: v.label })
    onClose()
  }

  const del = async (id: string) => {
    await window.api.deleteVersion(id)
    if (diffId === id) setDiffId(null)
    await load()
  }

  const diffVersion = versions.find((v) => v.id === diffId)

  return (
    <Modal title="Version history" onClose={onClose} width={720}>
      <div style={{ display: 'flex', gap: 8, marginBottom: 14 }}>
        <input
          className="input"
          placeholder="Label this snapshot (e.g. 'Before Stripe edits')"
          value={label}
          onChange={(e) => setLabel(e.target.value)}
        />
        <button className="btn primary" onClick={snapshot}>
          <Save size={14} /> Snapshot now
        </button>
      </div>

      {versions.length === 0 ? (
        <div className="empty" style={{ padding: 24 }}>
          No versions yet. Snapshots are also created automatically when you save a
          resume to an application.
        </div>
      ) : (
        <div style={{ maxHeight: 340, overflow: 'auto' }}>
          {versions.map((v) => (
            <div
              key={v.id}
              className="card"
              style={{ marginBottom: 8, padding: 10, display: 'flex', alignItems: 'center', gap: 10 }}
            >
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 13, fontWeight: 500 }}>{v.label}</div>
                <div className="faint" style={{ fontSize: 11 }}>
                  {new Date(v.createdAt).toLocaleString()}
                </div>
              </div>
              <button className="btn ghost sm" onClick={() => setDiffId(diffId === v.id ? null : v.id)}>
                <GitCompare size={13} /> Diff
              </button>
              <button className="btn ghost sm" onClick={() => restore(v)}>
                <RotateCcw size={13} /> Restore
              </button>
              <button className="btn ghost sm danger" onClick={() => del(v.id)}>
                <Trash2 size={13} />
              </button>
            </div>
          ))}
        </div>
      )}

      {diffVersion && (
        <div style={{ marginTop: 12 }}>
          <div className="label" style={{ marginBottom: 6 }}>
            Diff: “{diffVersion.label}” → current
          </div>
          <div
            className="mono"
            style={{
              maxHeight: 220,
              overflow: 'auto',
              fontSize: 11,
              border: '1px solid var(--border)',
              borderRadius: 8,
              padding: 8,
              background: 'var(--bg)'
            }}
          >
            {diffLines(diffVersion.content, editorContent).map((op, i) => (
              <div
                key={i}
                style={{
                  whiteSpace: 'pre-wrap',
                  color:
                    op.type === 'add'
                      ? 'var(--green)'
                      : op.type === 'del'
                        ? 'var(--red)'
                        : 'var(--text-dim)',
                  background:
                    op.type === 'add'
                      ? 'rgba(78,201,143,0.08)'
                      : op.type === 'del'
                        ? 'rgba(240,115,106,0.08)'
                        : 'transparent'
                }}
              >
                {op.type === 'add' ? '+ ' : op.type === 'del' ? '- ' : '  '}
                {op.text || ' '}
              </div>
            ))}
          </div>
        </div>
      )}
    </Modal>
  )
}
