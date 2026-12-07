import { useMemo, useState } from 'react'
import {
  RefreshCw,
  ExternalLink,
  Plus,
  Search,
  Globe,
  Inbox,
  Sparkles,
  Trash2,
  AlertTriangle
} from 'lucide-react'
import { useApp } from '../store/appStore'
import type { JobListing } from '../../shared/types'

type Tab = 'listings' | 'captured'

export default function JobsBoardView() {
  const {
    listings,
    listingSync,
    syncListings,
    captures,
    loadApplications,
    setJobDescription,
    setView,
    loadCaptures,
    pushToast
  } = useApp()
  const [tab, setTab] = useState<Tab>('listings')
  const [query, setQuery] = useState('')
  const [source, setSource] = useState('all')
  const [activeOnly, setActiveOnly] = useState(true)
  const [syncing, setSyncing] = useState(false)

  const sources = useMemo(() => {
    const set = new Map<string, string>()
    for (const l of listings) set.set(l.sourceId, l.sourceName)
    return [...set.entries()]
  }, [listings])

  const filtered = useMemo(() => {
    const q = query.toLowerCase()
    return listings
      .filter((l) => (activeOnly ? l.active : true))
      .filter((l) => (source === 'all' ? true : l.sourceId === source))
      .filter((l) =>
        q
          ? l.company.toLowerCase().includes(q) ||
            l.title.toLowerCase().includes(q) ||
            l.location.toLowerCase().includes(q)
          : true
      )
      .slice(0, 400)
  }, [listings, query, source, activeOnly])

  const doSync = async () => {
    setSyncing(true)
    await syncListings()
    setSyncing(false)
  }

  const track = async (l: JobListing) => {
    await window.api.createApplication({
      company: l.company,
      title: l.title,
      jobUrl: l.url,
      location: l.location,
      status: 'saved',
      listingId: l.id,
      tags: l.category ? [l.category] : []
    })
    await loadApplications()
    pushToast({ kind: 'green', title: 'Tracked', body: `${l.company} — ${l.title}` })
  }

  return (
    <>
      <div className="titlebar" />
      <div className="panel-head" style={{ borderTop: 'none' }}>
        <div style={{ display: 'flex', gap: 4 }}>
          <button className={`btn ghost sm ${tab === 'listings' ? 'primary' : ''}`} onClick={() => setTab('listings')}>
            <Globe size={14} /> Live Listings
          </button>
          <button className={`btn ghost sm ${tab === 'captured' ? 'primary' : ''}`} onClick={() => setTab('captured')}>
            <Inbox size={14} /> Captured {captures.length > 0 && `(${captures.length})`}
          </button>
        </div>
        {tab === 'listings' && (
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            {listingSync && (
              <span className="faint" style={{ fontSize: 11 }}>
                {listings.length} jobs · synced {new Date(listingSync.fetchedAt).toLocaleString()}
              </span>
            )}
            <button className="btn primary sm" onClick={doSync} disabled={syncing}>
              <RefreshCw size={14} className={syncing ? 'spin' : ''} /> Sync now
            </button>
          </div>
        )}
      </div>

      {tab === 'listings' ? (
        <>
          <div style={{ display: 'flex', gap: 8, padding: '12px 18px', alignItems: 'center' }}>
            <div style={{ position: 'relative', flex: 1, maxWidth: 320 }}>
              <Search size={13} style={{ position: 'absolute', left: 8, top: 8, color: 'var(--text-faint)' }} />
              <input
                className="input"
                style={{ paddingLeft: 26, height: 30 }}
                placeholder="Search company, role, location…"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>
            <select className="select" style={{ width: 220, height: 30 }} value={source} onChange={(e) => setSource(e.target.value)}>
              <option value="all">All sources</option>
              {sources.map(([id, name]) => (<option key={id} value={id}>{name}</option>))}
            </select>
            <label className="chip" style={{ cursor: 'pointer' }}>
              <input type="checkbox" checked={activeOnly} onChange={(e) => setActiveOnly(e.target.checked)} style={{ margin: 0 }} />
              active only
            </label>
          </div>

          <div className="scroll" style={{ padding: '0 18px 18px' }}>
            {listingSync?.errors.length ? (
              <div className="chip yellow" style={{ marginBottom: 10 }}>
                <AlertTriangle size={12} /> {listingSync.errors.length} source(s) failed to load
              </div>
            ) : null}
            {listings.length === 0 ? (
              <div className="empty">
                <Globe size={26} />
                <div style={{ fontWeight: 600, color: 'var(--text)' }}>Sync live job listings</div>
                <div>
                  Pulls open roles from community GitHub boards (SimplifyJobs, SpeedyApply,
                  and more). Configure sources in Settings.
                </div>
                <button className="btn primary" onClick={doSync} disabled={syncing}>
                  <RefreshCw size={14} className={syncing ? 'spin' : ''} /> Sync now
                </button>
              </div>
            ) : (
              <table className="table">
                <thead>
                  <tr>
                    <th>Company</th>
                    <th>Role</th>
                    <th>Location</th>
                    <th>Category</th>
                    <th>Source</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((l) => (
                    <tr key={l.id}>
                      <td style={{ fontWeight: 600 }}>
                        {l.company}
                        {!l.active && <span className="chip red" style={{ marginLeft: 6 }}>closed</span>}
                      </td>
                      <td>
                        {l.url ? (
                          <a href="#" onClick={(e) => { e.preventDefault(); void window.api.openExternal(l.url) }}>
                            {l.title || 'Role'} <ExternalLink size={11} style={{ verticalAlign: 'middle' }} />
                          </a>
                        ) : (l.title || '—')}
                      </td>
                      <td className="muted">{l.location || '—'}</td>
                      <td>{l.category ? <span className="chip">{l.category}</span> : '—'}</td>
                      <td className="faint" style={{ fontSize: 11 }}>{l.sourceName}</td>
                      <td>
                        <button className="btn ghost sm" onClick={() => track(l)} title="Track this job">
                          <Plus size={13} /> Track
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      ) : (
        <div className="scroll" style={{ padding: 18 }}>
          {captures.length === 0 ? (
            <div className="empty">
              <Inbox size={26} />
              <div style={{ fontWeight: 600, color: 'var(--text)' }}>No captured jobs yet</div>
              <div>
                Install the companion Chrome extension (see Settings), then click its icon on
                any job posting to send the description straight here as Markdown.
              </div>
            </div>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: 14 }}>
              {captures.map((c) => (
                <div key={c.id} className="card" style={{ display: 'flex', flexDirection: 'column' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontSize: 14, fontWeight: 600 }}>{c.title || 'Captured job'}</div>
                      <div className="muted" style={{ fontSize: 12 }}>{c.company}{c.location ? ` · ${c.location}` : ''}</div>
                    </div>
                    <button
                      className="btn ghost sm danger"
                      onClick={async () => { await window.api.clearCapture(c.id); await loadCaptures() }}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                  <div
                    className="muted"
                    style={{ fontSize: 11.5, margin: '10px 0', maxHeight: 90, overflow: 'hidden', lineHeight: 1.5 }}
                  >
                    {c.markdown.slice(0, 260)}…
                  </div>
                  <div style={{ display: 'flex', gap: 6, marginTop: 'auto' }}>
                    <button
                      className="btn primary sm"
                      onClick={() => { setJobDescription(c.markdown); setView('editor'); pushToast({ kind: 'green', title: 'Loaded into AI assistant' }) }}
                    >
                      <Sparkles size={13} /> Tailor to this
                    </button>
                    <button className="btn sm" onClick={async () => {
                      await window.api.createApplication({ company: c.company, title: c.title, jobUrl: c.url, location: c.location, status: 'saved', notes: c.markdown.slice(0, 500) })
                      await loadApplications()
                      pushToast({ kind: 'green', title: 'Tracked' })
                    }}>
                      <Plus size={13} /> Track
                    </button>
                    {c.url && (
                      <button className="btn ghost sm" onClick={() => void window.api.openExternal(c.url)}>
                        <ExternalLink size={13} />
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </>
  )
}
