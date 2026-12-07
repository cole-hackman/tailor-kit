import { useState } from 'react'
import Modal from './Modal'
import { useApp } from '../store/appStore'
import type { ApplicationStatus, CapturedJob } from '../../shared/types'

const STATUSES: ApplicationStatus[] = [
  'saved',
  'applied',
  'phone_screen',
  'interviewing',
  'offer',
  'rejected',
  'accepted'
]

/**
 * Snapshots the current resume as a version and creates a linked job
 * application, capturing the job URL for later reference.
 */
export default function SaveApplicationModal({
  onClose,
  prefill
}: {
  onClose: () => void
  prefill?: Partial<CapturedJob>
}) {
  const { activeResumeId, editorContent, jobDescription, loadApplications, pushToast, setView } =
    useApp()
  const [company, setCompany] = useState(prefill?.company ?? '')
  const [title, setTitle] = useState(prefill?.title ?? '')
  const [url, setUrl] = useState(prefill?.url ?? '')
  const [location, setLocation] = useState(prefill?.location ?? '')
  const [status, setStatus] = useState<ApplicationStatus>('applied')
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)

  const save = async () => {
    if (!company.trim() && !title.trim()) {
      pushToast({ kind: 'red', title: 'Add a company or title' })
      return
    }
    setSaving(true)
    // Snapshot the exact resume submitted.
    let versionId: string | undefined
    if (activeResumeId) {
      const v = await window.api.saveVersion(
        activeResumeId,
        editorContent,
        `Applied: ${company || title}`.slice(0, 60)
      )
      versionId = v.id
    }
    await window.api.createApplication({
      company: company.trim(),
      title: title.trim(),
      jobUrl: url.trim(),
      location: location.trim(),
      status,
      notes: notes.trim() || (jobDescription ? jobDescription.slice(0, 500) : ''),
      resumeId: activeResumeId ?? undefined,
      versionId,
      appliedAt: status === 'saved' ? undefined : Date.now()
    })
    await loadApplications()
    pushToast({ kind: 'green', title: 'Saved to applications', body: `${company || title}` })
    setSaving(false)
    setView('applications')
    onClose()
  }

  return (
    <Modal title="Save resume → job application" onClose={onClose}>
      <div className="row field">
        <div>
          <span className="label">Company</span>
          <input className="input" value={company} onChange={(e) => setCompany(e.target.value)} placeholder="Stripe" />
        </div>
        <div>
          <span className="label">Role / Title</span>
          <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Backend Engineer" />
        </div>
      </div>
      <div className="field">
        <span className="label">Job URL</span>
        <input className="input mono" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://…" style={{ fontSize: 12 }} />
      </div>
      <div className="row field">
        <div>
          <span className="label">Location</span>
          <input className="input" value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Remote / SF" />
        </div>
        <div>
          <span className="label">Status</span>
          <select className="select" value={status} onChange={(e) => setStatus(e.target.value as ApplicationStatus)}>
            {STATUSES.map((s) => (
              <option key={s} value={s}>{s.replace('_', ' ')}</option>
            ))}
          </select>
        </div>
      </div>
      <div className="field">
        <span className="label">Notes</span>
        <textarea className="textarea" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Referral from…, deadline…, etc." style={{ minHeight: 60 }} />
      </div>
      <div className="faint" style={{ fontSize: 11 }}>
        The current resume is snapshotted as a version so you can always see exactly
        what you submitted.
      </div>
      <div className="modal-actions">
        <button className="btn" onClick={onClose}>Cancel</button>
        <button className="btn primary" onClick={save} disabled={saving}>
          {saving ? 'Saving…' : 'Save application'}
        </button>
      </div>
    </Modal>
  )
}
