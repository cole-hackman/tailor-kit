import { useEffect } from 'react'
import {
  FileText,
  LayoutGrid,
  Briefcase,
  Globe,
  Settings as SettingsIcon
} from 'lucide-react'
import { useApp, type View } from './store/appStore'
import EditorView from './components/EditorView'
import TemplatesView from './components/TemplatesView'
import ApplicationsView from './components/ApplicationsView'
import JobsBoardView from './components/JobsBoardView'
import SettingsView from './components/SettingsView'
import Toasts from './components/Toasts'
import AutoTailorBanner from './components/AutoTailorBanner'

const RAIL: { view: View; label: string; icon: React.ReactNode }[] = [
  { view: 'editor', label: 'Editor', icon: <FileText size={18} /> },
  { view: 'templates', label: 'Library', icon: <LayoutGrid size={18} /> },
  { view: 'applications', label: 'Applied', icon: <Briefcase size={18} /> },
  { view: 'jobs', label: 'Jobs', icon: <Globe size={18} /> },
  { view: 'settings', label: 'Settings', icon: <SettingsIcon size={18} /> }
]

export default function App() {
  const { ready, view, setView, init, applications, captures } = useApp()

  useEffect(() => {
    void init()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    const theme = useApp.getState().settings?.theme ?? 'system'
    const root = document.documentElement
    if (theme === 'system') root.removeAttribute('data-theme')
    else root.setAttribute('data-theme', theme)
  }, [ready])

  const activeApps = applications.filter(
    (a) => a.status !== 'rejected' && a.status !== 'accepted'
  ).length

  return (
    <div className="app">
      <nav className="railbar">
        {RAIL.map((r) => (
          <button
            key={r.view}
            className={`rail-btn ${view === r.view ? 'active' : ''}`}
            onClick={() => setView(r.view)}
            title={r.label}
          >
            {r.icon}
            <span>{r.label}</span>
            {r.view === 'applications' && activeApps > 0 && (
              <span className="rail-badge">{activeApps}</span>
            )}
            {r.view === 'jobs' && captures.length > 0 && (
              <span className="rail-badge">{captures.length}</span>
            )}
          </button>
        ))}
        <div className="rail-spacer" />
      </nav>

      <main className="view">
        {!ready ? (
          <div className="empty">Loading…</div>
        ) : (
          <>
            <AutoTailorBanner />
            {view === 'editor' && <EditorView />}
            {view === 'templates' && <TemplatesView />}
            {view === 'applications' && <ApplicationsView />}
            {view === 'jobs' && <JobsBoardView />}
            {view === 'settings' && <SettingsView />}
          </>
        )}
      </main>

      <Toasts />
    </div>
  )
}
