import { useEffect, useState } from 'react'
import {
  Key,
  Cpu,
  Palette,
  Globe,
  Puzzle,
  Check,
  X,
  RefreshCw,
  Copy,
  Eye,
  EyeOff
} from 'lucide-react'
import { useApp } from '../store/appStore'
import type { EngineInfo, JobSource, LatexEngine } from '../../shared/types'

const MODELS = [
  { id: 'claude-sonnet-4-5', label: 'Claude Sonnet 4.5 (recommended)' },
  { id: 'claude-opus-4-5', label: 'Claude Opus 4.5 (most capable)' },
  { id: 'claude-haiku-4-5-20251001', label: 'Claude Haiku 4.5 (fastest)' }
]

const ENGINES: LatexEngine[] = ['auto', 'tectonic', 'pdflatex', 'latexmk', 'xelatex']

export default function SettingsView() {
  const { settings, saveSettings, engines } = useApp()
  const [apiKey, setApiKey] = useState('')
  const [showKey, setShowKey] = useState(false)
  const [bridge, setBridge] = useState<{ running: boolean; port: number; token: string } | null>(null)
  const [copied, setCopied] = useState('')

  useEffect(() => {
    setApiKey(settings?.anthropicApiKey ?? '')
  }, [settings?.anthropicApiKey])

  useEffect(() => {
    void window.api.getBridgeInfo().then(setBridge)
  }, [settings?.bridgeEnabled])

  if (!settings) return null

  const copy = (text: string, what: string) => {
    void navigator.clipboard.writeText(text)
    setCopied(what)
    setTimeout(() => setCopied(''), 1500)
  }

  const regenToken = async () => {
    const t = await window.api.regenerateToken()
    setBridge((b) => (b ? { ...b, token: t } : b))
  }

  const toggleSource = (id: string, enabled: boolean) => {
    const next = settings.jobSources.map((s) => (s.id === id ? { ...s, enabled } : s))
    void saveSettings({ jobSources: next })
  }

  return (
    <>
      <div className="titlebar" />
      <div className="panel-head" style={{ borderTop: 'none' }}>
        <div className="section-title">Settings</div>
      </div>

      <div className="scroll" style={{ padding: 20, maxWidth: 780 }}>
        {/* AI */}
        <Section icon={<Key size={15} />} title="AI Assistant (Anthropic)">
          <span className="label">API Key</span>
          <div style={{ display: 'flex', gap: 8 }}>
            <div style={{ position: 'relative', flex: 1 }}>
              <input
                className="input mono"
                type={showKey ? 'text' : 'password'}
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                onBlur={() => saveSettings({ anthropicApiKey: apiKey })}
                placeholder="sk-ant-…"
                style={{ fontSize: 12 }}
              />
              <button
                className="btn ghost sm"
                style={{ position: 'absolute', right: 4, top: 4 }}
                onClick={() => setShowKey((s) => !s)}
              >
                {showKey ? <EyeOff size={13} /> : <Eye size={13} />}
              </button>
            </div>
            <button className="btn primary" onClick={() => saveSettings({ anthropicApiKey: apiKey })}>
              Save
            </button>
          </div>
          <div className="faint" style={{ fontSize: 11, marginTop: 6 }}>
            Stored locally on your Mac only. Get a key at{' '}
            <a href="#" onClick={(e) => { e.preventDefault(); void window.api.openExternal('https://console.anthropic.com/settings/keys') }} style={{ color: 'var(--accent)' }}>
              console.anthropic.com
            </a>.
          </div>

          <div style={{ marginTop: 14 }}>
            <span className="label">Model</span>
            <select className="select" value={settings.model} onChange={(e) => saveSettings({ model: e.target.value })}>
              {MODELS.map((m) => (<option key={m.id} value={m.id}>{m.label}</option>))}
            </select>
          </div>
        </Section>

        {/* LaTeX engine */}
        <Section icon={<Cpu size={15} />} title="LaTeX Engine">
          <div className="row" style={{ alignItems: 'flex-end' }}>
            <div>
              <span className="label">Preferred engine</span>
              <select className="select" value={settings.latexEngine} onChange={(e) => saveSettings({ latexEngine: e.target.value as LatexEngine })}>
                {ENGINES.map((e) => (<option key={e} value={e}>{e}</option>))}
              </select>
            </div>
          </div>
          <div style={{ marginTop: 12, display: 'flex', flexDirection: 'column', gap: 6 }}>
            {engines.map((e) => (<EngineRow key={e.engine} info={e} />))}
          </div>
          {engines.every((e) => !e.available) && (
            <div className="card" style={{ marginTop: 12, borderColor: 'var(--yellow)' }}>
              <strong style={{ fontSize: 13 }}>No LaTeX engine detected</strong>
              <div className="muted" style={{ fontSize: 12, marginTop: 6 }}>
                Install one via Homebrew, then reopen the app:
              </div>
              <pre className="mono" style={{ fontSize: 11.5, background: 'var(--bg)', padding: 10, borderRadius: 6, marginTop: 8 }}>
{`# Recommended — small, auto-downloads packages
brew install tectonic

# Or a full/standard TeX distribution
brew install --cask mactex-no-gui`}
              </pre>
            </div>
          )}
        </Section>

        {/* Appearance */}
        <Section icon={<Palette size={15} />} title="Appearance">
          <span className="label">Theme</span>
          <div style={{ display: 'flex', gap: 8 }}>
            {(['system', 'dark', 'light'] as const).map((t) => (
              <button
                key={t}
                className={`btn ${settings.theme === t ? 'primary' : ''}`}
                onClick={() => {
                  saveSettings({ theme: t })
                  const root = document.documentElement
                  if (t === 'system') root.removeAttribute('data-theme')
                  else root.setAttribute('data-theme', t)
                }}
              >
                {t}
              </button>
            ))}
          </div>
        </Section>

        {/* Job sources */}
        <Section icon={<Globe size={15} />} title="Job Listing Sources">
          <div className="faint" style={{ fontSize: 12, marginBottom: 10 }}>
            Community GitHub boards synced into your Jobs tab. Toggle the ones you want.
          </div>
          {settings.jobSources.map((s) => (<SourceRow key={s.id} source={s} onToggle={toggleSource} />))}
        </Section>

        {/* Browser extension bridge */}
        <Section icon={<Puzzle size={15} />} title="Browser Capture Extension">
          <label className="chip" style={{ cursor: 'pointer', marginBottom: 12 }}>
            <input
              type="checkbox"
              checked={settings.bridgeEnabled}
              onChange={(e) => saveSettings({ bridgeEnabled: e.target.checked })}
              style={{ margin: 0 }}
            />
            Enable local bridge {bridge?.running ? <span className="chip green" style={{ marginLeft: 4 }}>running</span> : <span className="chip" style={{ marginLeft: 4 }}>stopped</span>}
          </label>
          <div className="faint" style={{ fontSize: 12, marginBottom: 10, lineHeight: 1.6 }}>
            The companion Chrome extension (in the <span className="mono">app/extension/</span> folder of this
            project) lets you send a job posting's description — converted to Markdown — plus its URL straight
            into this app. Load it via <span className="mono">chrome://extensions → Load unpacked</span>, then paste
            the connection details below into the extension's options.
          </div>
          {bridge && (
            <div className="card" style={{ padding: 12 }}>
              <Field label="Bridge URL" value={`http://127.0.0.1:${bridge.port}`} onCopy={() => copy(`http://127.0.0.1:${bridge.port}`, 'url')} copied={copied === 'url'} />
              <Field label="Pairing Token" value={bridge.token} mono onCopy={() => copy(bridge.token, 'token')} copied={copied === 'token'} secret />
              <button className="btn sm" style={{ marginTop: 8 }} onClick={regenToken}>
                <RefreshCw size={13} /> Regenerate token
              </button>
            </div>
          )}
        </Section>

        <div style={{ height: 40 }} />
      </div>
    </>
  )
}

function Section({ icon, title, children }: { icon: React.ReactNode; title: string; children: React.ReactNode }) {
  return (
    <div className="card" style={{ marginBottom: 16 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
        <span style={{ color: 'var(--accent)' }}>{icon}</span>
        <strong style={{ fontSize: 14 }}>{title}</strong>
      </div>
      {children}
    </div>
  )
}

function EngineRow({ info }: { info: EngineInfo }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5 }}>
      {info.available ? <Check size={14} color="var(--green)" /> : <X size={14} color="var(--text-faint)" />}
      <span style={{ width: 80, fontWeight: 500 }}>{info.engine}</span>
      {info.available ? (
        <span className="faint mono" style={{ fontSize: 11 }}>{info.version || info.path}</span>
      ) : (
        <span className="faint">not installed</span>
      )}
    </div>
  )
}

function SourceRow({ source, onToggle }: { source: JobSource; onToggle: (id: string, v: boolean) => void }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '6px 0', borderBottom: '1px solid var(--border-soft)' }}>
      <input type="checkbox" checked={source.enabled} onChange={(e) => onToggle(source.id, e.target.checked)} />
      <div style={{ flex: 1 }}>
        <div style={{ fontSize: 12.5, fontWeight: 500 }}>{source.name}</div>
        <div className="faint mono" style={{ fontSize: 10.5 }}>{source.repo ?? source.url}</div>
      </div>
    </div>
  )
}

function Field({ label, value, mono, secret, onCopy, copied }: { label: string; value: string; mono?: boolean; secret?: boolean; onCopy: () => void; copied: boolean }) {
  const [reveal, setReveal] = useState(false)
  const shown = secret && !reveal ? '•'.repeat(Math.min(value.length, 24)) : value
  return (
    <div style={{ marginBottom: 10 }}>
      <span className="label">{label}</span>
      <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
        <code className={mono ? 'mono' : ''} style={{ flex: 1, background: 'var(--bg)', padding: '6px 8px', borderRadius: 6, fontSize: 11.5, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {shown}
        </code>
        {secret && (
          <button className="btn ghost sm" onClick={() => setReveal((r) => !r)}>
            {reveal ? <EyeOff size={13} /> : <Eye size={13} />}
          </button>
        )}
        <button className="btn sm" onClick={onCopy}>
          {copied ? <Check size={13} color="var(--green)" /> : <Copy size={13} />}
        </button>
      </div>
    </div>
  )
}
