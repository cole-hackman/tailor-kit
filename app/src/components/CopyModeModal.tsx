import { useMemo, useState } from 'react'
import { Copy, Check, ClipboardList, FileText } from 'lucide-react'
import Modal from './Modal'
import { parseResume, type ParsedResume } from '../../shared/resumeParse'

/**
 * "Copy-paste mode" — parses the current resume into plain-text, individually
 * copyable fields so you can quickly fill in external application forms
 * (Workday/Greenhouse/Lever) that ask for company, title, dates, and bullet
 * descriptions one field at a time.
 */
export default function CopyModeModal({
  latex,
  resumeName,
  onClose
}: {
  latex: string
  resumeName: string
  onClose: () => void
}) {
  const parsed: ParsedResume = useMemo(() => parseResume(latex), [latex])
  const [copiedKey, setCopiedKey] = useState('')

  const copy = (text: string, key: string) => {
    void navigator.clipboard.writeText(text)
    setCopiedKey(key)
    setTimeout(() => setCopiedKey((k) => (k === key ? '' : k)), 1400)
  }

  const CopyBtn = ({ text, k, label }: { text: string; k: string; label?: string }) => (
    <button
      className="btn ghost sm"
      onClick={() => copy(text, k)}
      title="Copy"
      disabled={!text}
    >
      {copiedKey === k ? <Check size={13} color="var(--green)" /> : <Copy size={13} />}
      {label && <span>{label}</span>}
    </button>
  )

  const Field = ({ label, value, k }: { label: string; value: string; k: string }) => (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '5px 0' }}>
      <span className="faint" style={{ fontSize: 11, width: 84, flexShrink: 0 }}>{label}</span>
      <span style={{ flex: 1, fontSize: 12.5, wordBreak: 'break-word' }}>{value || <span className="faint">—</span>}</span>
      <CopyBtn text={value} k={k} />
    </div>
  )

  return (
    <Modal title="Copy fields for applications" onClose={onClose} width={640}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
        <span className="muted" style={{ fontSize: 12 }}>
          <ClipboardList size={13} style={{ verticalAlign: 'middle', marginRight: 4 }} />
          Plain-text pieces of <strong>{resumeName}</strong> — click any value to copy.
        </span>
        <button className="btn sm primary" onClick={() => copy(parsed.plainText, 'all')}>
          {copiedKey === 'all' ? <Check size={13} /> : <FileText size={13} />} Copy full plain-text
        </button>
      </div>

      <div style={{ maxHeight: '64vh', overflow: 'auto', paddingRight: 4 }}>
        {/* Contact */}
        <div className="card" style={{ marginBottom: 12, padding: 12 }}>
          <div className="label" style={{ marginBottom: 4 }}>Contact</div>
          <Field label="Name" value={parsed.name} k="name" />
          <Field label="Email" value={parsed.email} k="email" />
          <Field label="Phone" value={parsed.phone} k="phone" />
          <Field label="Location" value={parsed.location} k="loc" />
          {parsed.links.map((l, i) => (
            <Field key={i} label={l.label || 'Link'} value={l.url} k={`link${i}`} />
          ))}
        </div>

        {/* Sections */}
        {parsed.sections.map((s, si) => (
          <div key={si} className="card" style={{ marginBottom: 12, padding: 12 }}>
            <div className="label" style={{ marginBottom: 8 }}>{s.heading}</div>

            {/* Skills / summary / misc lines */}
            {s.lines.map((line, li) => (
              <div key={li} style={{ display: 'flex', gap: 8, alignItems: 'flex-start', padding: '4px 0' }}>
                <span style={{ flex: 1, fontSize: 12.5, lineHeight: 1.45 }}>{line}</span>
                <CopyBtn text={line} k={`s${si}l${li}`} />
              </div>
            ))}

            {/* Structured experience entries */}
            {s.entries.map((e, ei) => (
              <div
                key={ei}
                style={{
                  borderTop: s.lines.length || ei ? '1px solid var(--border-soft)' : 'none',
                  paddingTop: 10,
                  marginTop: ei || s.lines.length ? 10 : 0
                }}
              >
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
                  <Field label="Title" value={e.title} k={`s${si}e${ei}t`} />
                  <Field label="Company" value={e.company} k={`s${si}e${ei}c`} />
                  <Field label="Dates" value={e.dates} k={`s${si}e${ei}d`} />
                  <Field label="Location" value={e.location} k={`s${si}e${ei}loc`} />
                </div>
                {e.bullets.length > 0 && (
                  <div style={{ marginTop: 6 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span className="faint" style={{ fontSize: 11 }}>Description</span>
                      <div style={{ display: 'flex', gap: 4 }}>
                        <CopyBtn text={e.bullets.map((b) => `• ${b}`).join('\n')} k={`s${si}e${ei}ball`} label="All bullets" />
                        <CopyBtn text={e.bullets.join(' ')} k={`s${si}e${ei}bpara`} label="As paragraph" />
                      </div>
                    </div>
                    {e.bullets.map((b, bi) => (
                      <div key={bi} style={{ display: 'flex', gap: 8, alignItems: 'flex-start', padding: '3px 0' }}>
                        <span style={{ color: 'var(--text-faint)' }}>•</span>
                        <span style={{ flex: 1, fontSize: 12.5, lineHeight: 1.45 }}>{b}</span>
                        <CopyBtn text={b} k={`s${si}e${ei}b${bi}`} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}

            {s.lines.length === 0 && s.entries.length === 0 && (
              <div className="faint" style={{ fontSize: 12 }}>No parsable content.</div>
            )}
          </div>
        ))}

        {parsed.sections.length === 0 && (
          <div className="empty">Couldn't parse structured fields — use “Copy full plain-text” above.</div>
        )}
      </div>
    </Modal>
  )
}
