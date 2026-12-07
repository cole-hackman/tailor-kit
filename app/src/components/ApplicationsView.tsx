import { useMemo, useState } from 'react'
import {
  Plus,
  ExternalLink,
  Trash2,
  FileText,
  Search
} from 'lucide-react'
import { useApp } from '../store/appStore'
import Modal from './Modal'
import type { ApplicationStatus, JobApplication } from '../../shared/types'

const STATUSES: ApplicationStatus[] = [
  'saved',
  'applied',
  'phone_screen',
  'interviewing',
  'offer',
  'rejected',
  'accepted'
]

const STATUS_COLOR: Record<ApplicationStatus, string> = {
  saved: '',
  applied: 'accent',
  phone_screen: 'yellow',
  interviewing: 'yellow',
  offer: 'green',
  accepted: 'green',
  rejected: 'red'
}

export default function ApplicationsView() {
  const { applications, loadApplications, resumes, openResume, pushToast } = useApp()
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<ApplicationStatus | 'all'>('all')
  const [editing, setEditing] = useState<JobApplication | null>(null)
  const [creating, setCreating] = useState(false)

  const stats = useMemo(() => {
    const s: Record<string, number> = {}
    for (const a of applications) s[a.status] = (s[a.status] ?? 0) + 1
    return s
  }, [applications])

  const filtered = applications.filter((a) => {
    if (filter !== 'all' && a.status !== filter) return false
    if (query) {
      const q = query.toLowerCase()
      return (
        a.company.toLowerCase().includes(q) ||
        a.title.toLowerCase().includes(q) ||
        a.tags.some((t) => t.toLowerCase().includes(q))
      )
    }
    return true
  })

  const setStatus = async (a: JobApplication, status: ApplicationStatus) => {
    await window.api.saveApplication({
      ...a,
      status,
      appliedAt: a.appliedAt ?? (status !== 'saved' ? Date.now() : undefined)
    })
    await loadApplications()
  }

  const del = async (id: string) => {
    await window.api.deleteApplication(id)
    await loadApplications()
  }

  const openResumeVersion = async (a: JobApplication) => {
    if (!a.resumeId) {
      pushToast({ kind: 'info', title: 'No resume linked to this application' })
      return
    }
    await openResume(a.resumeId)
    if (a.versionId) {
      const versions = await window.api.listVersions(a.resumeId)
      const v = versions.find((x) => x.id === a.versionId)
      if (v) {
        useApp.getState().setEditorContent(v.content)
        pushToast({ kind: 'green', title: 'Loaded the exact resume you submitted' })
      }
    }
  }

  return (
    <>
      <div className="titlebar" />
      <div className="panel-head" style={{ borderTop: 'none' }}>
        <div className="section-title">Applications</div>
        <button className="btn primary sm" onClick={() => setCreating(true)}>
          <Plus size={14} /> Add application
        </button>
      </div>

      {/* Stat pills */}
      <div style={{ display: 'flex', gap: 8, padding: '12px 18px', flexWrap: 'wrap' }}>
        <button
          className={`chip ${filter === 'all' ? 'accent' : ''}`}
          onClick={() => setFilter('all')}
          style={{ cursor: 'pointer' }}
        >
          All {applications.length}
        </button>
        {STATUSES.map((s) => (
          <button
            key={s}
            className={`chip ${filter === s ? STATUS_COLOR[s] || 'accent' : ''}`}
            onClick={() => setFilter(s)}
            style={{ cursor: 'pointer' }}
          >
            {s.replace('_', ' ')} {stats[s] ?? 0}
          </button>
        ))}
        <div style={{ marginLeft: 'auto', position: 'relative' }}>
          <Search size={13} style={{ position: 'absolute', left: 8, top: 8, color: 'var(--text-faint)' }} />
          <input
            className="input"
            style={{ paddingLeft: 26, width: 200, height: 30 }}
            placeholder="Search…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
      </div>

      <div className="scroll" style={{ padding: '0 18px 18px' }}>
        {filtered.length === 0 ? (
          <div className="empty">
            No applications yet. Tailor a resume, then hit <strong>Apply</strong> in the
            editor — or add one here.
          </div>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Company</th>
                <th>Role</th>
                <th>Location</th>
                <th>Status</th>
                <th>Applied</th>
                <th>Resume</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((a) => (
                <tr key={a.id}>
                  <td style={{ fontWeight: 600 }}>
                    <button
                      className="btn ghost sm"
                      style={{ padding: 0, fontWeight: 600 }}
                      onClick={() => setEditing(a)}
                    >
                      {a.company || '—'}
                    </button>
                  </td>
                  <td>
                    {a.jobUrl ? (
                      <a href="#" onClick={(e) => { e.preventDefault(); void window.api.openExternal(a.jobUrl) }}>
                        {a.title || 'Role'} <ExternalLink size={11} style={{ verticalAlign: 'middle' }} />
                      </a>
                    ) : (
                      a.title || '—'
                    )}
                  </td>
                  <td className="muted">{a.location || '—'}</td>
                  <td>
                    <select
                      className="select"
                      style={{ height: 28, padding: '2px 6px', width: 130 }}
                      value={a.status}
                      onChange={(e) => setStatus(a, e.target.value as ApplicationStatus)}
                    >
                      {STATUSES.map((s) => (
                        <option key={s} value={s}>{s.replace('_', ' ')}</option>
                      ))}
                    </select>
                  </td>
                  <td className="muted">
                    {a.appliedAt ? new Date(a.appliedAt).toLocaleDateString() : '—'}
                  </td>
                  <td>
                    {a.resumeId ? (
                      <button className="btn ghost sm" onClick={() => openResumeVersion(a)} title="Open submitted resume">
                        <FileText size={13} /> {resumes.find((r) => r.id === a.resumeId)?.name?.slice(0, 14) ?? 'view'}
                      </button>
                    ) : (
                      <span className="faint">—</span>
                    )}
                  </td>
                  <td>
                    <button className="btn ghost sm danger" onClick={() => del(a.id)}>
                      <Trash2 size={13} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {(editing || creating) && (
        <ApplicationModal
          app={editing}
          onClose={() => {
            setEditing(null)
            setCreating(false)
          }}
        />
      )}
    </>
  )
}

function ApplicationModal({
  app,
  onClose
}: {
  app: JobApplication | null
  onClose: () => void
}) {
  const { loadApplications, resumes } = useApp()
  const [company, setCompany] = useState(app?.company ?? '')
  const [title, setTitle] = useState(app?.title ?? '')
  const [jobUrl, setJobUrl] = useState(app?.jobUrl ?? '')
  const [location, setLocation] = useState(app?.location ?? '')
  const [status, setStatus] = useState<ApplicationStatus>(app?.status ?? 'saved')
  const [compensation, setCompensation] = useState(app?.compensation ?? '')
  const [tags, setTags] = useState((app?.tags ?? []).join(', '))
  const [notes, setNotes] = useState(app?.notes ?? '')
  const [resumeId, setResumeId] = useState(app?.resumeId ?? '')

  const save = async () => {
    const base: Partial<JobApplication> = {
      company: company.trim(),
      title: title.trim(),
      jobUrl: jobUrl.trim(),
      location: location.trim(),
      status,
      compensation: compensation.trim(),
      tags: tags.split(',').map((t) => t.trim()).filter(Boolean),
      notes: notes.trim(),
      resumeId: resumeId || undefined
    }
    if (app) {
      await window.api.saveApplication({ ...app, ...base } as JobApplication)
    } else {
      await window.api.createApplication({
        ...base,
        appliedAt: status !== 'saved' ? Date.now() : undefined
      })
    }
    await loadApplications()
    onClose()
  }

  return (
    <Modal title={app ? 'Edit application' : 'Add application'} onClose={onClose}>
      <div className="row field">
        <div>
          <span className="label">Company</span>
          <input className="input" value={company} onChange={(e) => setCompany(e.target.value)} />
        </div>
        <div>
          <span className="label">Role</span>
          <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} />
        </div>
      </div>
      <div className="field">
        <span className="label">Job URL</span>
        <input className="input mono" style={{ fontSize: 12 }} value={jobUrl} onChange={(e) => setJobUrl(e.target.value)} />
      </div>
      <div className="row field">
        <div>
          <span className="label">Location</span>
          <input className="input" value={location} onChange={(e) => setLocation(e.target.value)} />
        </div>
        <div>
          <span className="label">Status</span>
          <select className="select" value={status} onChange={(e) => setStatus(e.target.value as ApplicationStatus)}>
            {STATUSES.map((s) => (<option key={s} value={s}>{s.replace('_', ' ')}</option>))}
          </select>
        </div>
      </div>
      <div className="row field">
        <div>
          <span className="label">Compensation</span>
          <input className="input" value={compensation} onChange={(e) => setCompensation(e.target.value)} placeholder="$180k + equity" />
        </div>
        <div>
          <span className="label">Tags (comma-sep)</span>
          <input className="input" value={tags} onChange={(e) => setTags(e.target.value)} placeholder="referral, dream, remote" />
        </div>
      </div>
      <div className="field">
        <span className="label">Linked resume</span>
        <select className="select" value={resumeId} onChange={(e) => setResumeId(e.target.value)}>
          <option value="">None</option>
          {resumes.map((r) => (<option key={r.id} value={r.id}>{r.name}</option>))}
        </select>
      </div>
      <div className="field">
        <span className="label">Notes</span>
        <textarea className="textarea" value={notes} onChange={(e) => setNotes(e.target.value)} style={{ minHeight: 70 }} />
      </div>
      <div className="modal-actions">
        <button className="btn" onClick={onClose}>Cancel</button>
        <button className="btn primary" onClick={save}>Save</button>
      </div>
    </Modal>
  )
}
