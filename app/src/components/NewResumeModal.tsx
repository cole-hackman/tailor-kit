import { useState } from 'react'
import Modal from './Modal'
import { useApp } from '../store/appStore'

export default function NewResumeModal({ onClose }: { onClose: () => void }) {
  const { templates, createResume } = useApp()
  const [name, setName] = useState('')
  const [templateId, setTemplateId] = useState(templates[0]?.id ?? '')
  const [creating, setCreating] = useState(false)

  const tpl = templates.find((t) => t.id === templateId)

  const create = async () => {
    if (!tpl) return
    setCreating(true)
    await createResume({
      name: name.trim() || `${tpl.name} Resume`,
      role: tpl.role,
      content: tpl.content,
      templateId: tpl.id
    })
    setCreating(false)
    onClose()
  }

  return (
    <Modal title="New resume" onClose={onClose}>
      <div className="field">
        <span className="label">Name</span>
        <input
          className="input"
          value={name}
          autoFocus
          onChange={(e) => setName(e.target.value)}
          placeholder={tpl ? `${tpl.name} Resume` : 'My Resume'}
        />
      </div>
      <div className="field">
        <span className="label">Start from template</span>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {templates.map((t) => (
            <button
              key={t.id}
              onClick={() => setTemplateId(t.id)}
              className="card"
              style={{
                textAlign: 'left',
                borderColor: t.id === templateId ? 'var(--accent)' : 'var(--border)',
                background: t.id === templateId ? 'var(--accent-soft)' : 'var(--bg-elev)',
                cursor: 'pointer'
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <strong style={{ fontSize: 13 }}>{t.name}</strong>
                <span className="chip">{t.role}</span>
              </div>
              <div className="muted" style={{ fontSize: 11.5, marginTop: 4 }}>{t.description}</div>
            </button>
          ))}
        </div>
      </div>
      <div className="modal-actions">
        <button className="btn" onClick={onClose}>Cancel</button>
        <button className="btn primary" onClick={create} disabled={creating || !tpl}>
          {creating ? 'Creating…' : 'Create resume'}
        </button>
      </div>
    </Modal>
  )
}
