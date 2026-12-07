import { useState } from 'react'
import { Plus, FilePlus2, Trash2, Lock } from 'lucide-react'
import { useApp } from '../store/appStore'
import Modal from './Modal'
import type { Template } from '../../shared/types'

export default function TemplatesView() {
  const { templates, loadTemplates, createResume, editorContent, activeResumeId, pushToast } =
    useApp()
  const [showSave, setShowSave] = useState(false)

  const use = async (t: Template) => {
    await createResume({
      name: `${t.name} Resume`,
      role: t.role,
      content: t.content,
      templateId: t.id
    })
    pushToast({ kind: 'green', title: 'Created resume from template', body: t.name })
  }

  const del = async (t: Template) => {
    if (t.builtIn) return
    await window.api.deleteTemplate(t.id)
    await loadTemplates()
  }

  return (
    <>
      <div className="titlebar" />
      <div className="panel-head" style={{ borderTop: 'none' }}>
        <div className="section-title">Template Library</div>
        <button
          className="btn primary sm"
          onClick={() => setShowSave(true)}
          disabled={!activeResumeId || !editorContent.trim()}
          title={activeResumeId ? 'Save current resume as a reusable template' : 'Open a resume first'}
        >
          <FilePlus2 size={14} /> Save current as template
        </button>
      </div>

      <div className="scroll" style={{ padding: 18 }}>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))',
            gap: 14
          }}
        >
          {templates.map((t) => (
            <div key={t.id} className="card" style={{ display: 'flex', flexDirection: 'column' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'start', gap: 8 }}>
                <div>
                  <div style={{ fontSize: 14, fontWeight: 600 }}>{t.name}</div>
                  <span className="chip accent" style={{ marginTop: 6 }}>{t.role}</span>
                </div>
                {t.builtIn ? (
                  <span className="chip" title="Built-in">
                    <Lock size={11} /> built-in
                  </span>
                ) : (
                  <button className="btn ghost sm danger" onClick={() => del(t)}>
                    <Trash2 size={13} />
                  </button>
                )}
              </div>
              <div className="muted" style={{ fontSize: 12, margin: '10px 0', flex: 1, lineHeight: 1.5 }}>
                {t.description}
              </div>
              <pre
                className="mono"
                style={{
                  fontSize: 9.5,
                  background: 'var(--bg)',
                  border: '1px solid var(--border-soft)',
                  borderRadius: 6,
                  padding: 8,
                  maxHeight: 90,
                  overflow: 'hidden',
                  color: 'var(--text-faint)',
                  margin: '0 0 10px'
                }}
              >
                {t.content.split('\n').slice(0, 8).join('\n')}
              </pre>
              <button className="btn primary" onClick={() => use(t)}>
                <Plus size={14} /> New resume from this
              </button>
            </div>
          ))}
        </div>
      </div>

      {showSave && <SaveTemplateModal onClose={() => setShowSave(false)} />}
    </>
  )
}

function SaveTemplateModal({ onClose }: { onClose: () => void }) {
  const { editorContent, resumes, activeResumeId, loadTemplates, pushToast } = useApp()
  const active = resumes.find((r) => r.id === activeResumeId)
  const [name, setName] = useState(active ? `${active.name} Template` : '')
  const [role, setRole] = useState(active?.role ?? '')
  const [description, setDescription] = useState('')

  const save = async () => {
    await window.api.createTemplate({
      name: name.trim() || 'Untitled Template',
      role: role.trim() || 'General',
      description: description.trim() || 'Custom template',
      content: editorContent
    })
    await loadTemplates()
    pushToast({ kind: 'green', title: 'Template saved' })
    onClose()
  }

  return (
    <Modal title="Save as template" onClose={onClose}>
      <div className="field">
        <span className="label">Name</span>
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} autoFocus />
      </div>
      <div className="field">
        <span className="label">Role</span>
        <input className="input" value={role} onChange={(e) => setRole(e.target.value)} placeholder="SWE, PM, Data…" />
      </div>
      <div className="field">
        <span className="label">Description</span>
        <textarea className="textarea" value={description} onChange={(e) => setDescription(e.target.value)} style={{ minHeight: 60 }} />
      </div>
      <div className="modal-actions">
        <button className="btn" onClick={onClose}>Cancel</button>
        <button className="btn primary" onClick={save}>Save template</button>
      </div>
    </Modal>
  )
}
