import { useEffect, useRef, useState } from 'react'
import {
  Send,
  Sparkles,
  Target,
  ListChecks,
  FileSearch,
  StopCircle,
  Check,
  Trash2,
  ClipboardPaste,
  FileSignature,
  LayoutGrid,
  BarChart3,
  Linkedin,
  MessageSquare,
  DollarSign,
  Scale,
  BookOpen,
  Wand2,
  Layers,
  Repeat,
  ClipboardList,
  X
} from 'lucide-react'
import { useApp } from '../store/appStore'
import type { ResumeSkill } from '../../shared/types'
import AtsPanel from './AtsPanel'

const SKILL_ICON: Record<string, React.ReactNode> = {
  tailor: <Target size={13} />,
  ats: <FileSearch size={13} />,
  bullets: <ListChecks size={13} />,
  quantify: <BarChart3 size={13} />,
  format: <Wand2 size={13} />,
  sections: <Layers size={13} />,
  analyze_jd: <Target size={13} />,
  summarize_jd: <Sparkles size={13} />,
  tech_resume: <ListChecks size={13} />,
  career_change: <Repeat size={13} />,
  cover_letter: <FileSignature size={13} />,
  form_answers: <ClipboardList size={13} />,
  linkedin: <Linkedin size={13} />,
  case_study: <BookOpen size={13} />,
  interview_prep: <MessageSquare size={13} />,
  negotiation: <DollarSign size={13} />,
  offer_compare: <Scale size={13} />
}

type Tab = 'chat' | 'ats'

const CATEGORY_LABEL: Record<string, string> = {
  optimize: 'Resume',
  strategy: 'Job strategy',
  documents: 'Documents',
  interview: 'Interview & offer',
  specialized: 'Specialized'
}

/** Skills shown as one-tap buttons; the rest live in the "All skills" sheet. */
const PINNED = ['tailor', 'ats', 'bullets', 'analyze_jd']

export default function ChatSidebar() {
  const {
    jobDescription,
    setJobDescription,
    chat,
    aiStreaming,
    aiDraft,
    runAi,
    cancelAi,
    applyAiDraft,
    clearChat,
    analyzeAts,
    settings,
    skills
  } = useApp()
  const [tab, setTab] = useState<Tab>('chat')
  const [input, setInput] = useState('')
  const [showAllSkills, setShowAllSkills] = useState(false)
  const scrollRef = useRef<HTMLDivElement>(null)

  const pinned = PINNED.map((id) => skills.find((s) => s.id === id)).filter(
    (s): s is NonNullable<typeof s> => Boolean(s)
  )
  const byCategory = skills
    .filter((s) => s.id !== 'freeform')
    .reduce<Record<string, typeof skills>>((acc, s) => {
      ;(acc[s.category] ??= []).push(s)
      return acc
    }, {})

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight })
  }, [chat, aiDraft])

  const send = (task: string, msg: string) => {
    void runAi(task, msg)
    if (jobDescription.trim()) void analyzeAts()
  }

  const onSubmit = () => {
    if (!input.trim() || aiStreaming) return
    send('freeform', input.trim())
    setInput('')
  }

  const pasteFromClipboard = async () => {
    try {
      const text = await navigator.clipboard.readText()
      if (text) setJobDescription(text)
    } catch {
      /* clipboard blocked; user can paste manually */
    }
  }

  return (
    <div className="view" style={{ height: '100%', width: '100%' }}>
      <div className="panel-head">
        <div style={{ display: 'flex', gap: 4 }}>
          <button
            className={`btn ghost sm ${tab === 'chat' ? 'primary' : ''}`}
            onClick={() => setTab('chat')}
          >
            <Sparkles size={13} /> AI Assistant
          </button>
          <button
            className={`btn ghost sm ${tab === 'ats' ? 'primary' : ''}`}
            onClick={() => {
              setTab('ats')
              void analyzeAts()
            }}
          >
            <Target size={13} /> ATS Score
          </button>
        </div>
        {tab === 'chat' && chat.length > 0 && (
          <button className="btn ghost sm" onClick={clearChat} title="Clear chat">
            <Trash2 size={13} />
          </button>
        )}
      </div>

      {/* Job description box (shared) */}
      <div style={{ padding: '10px 12px', borderBottom: '1px solid var(--border)' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
          <span className="label" style={{ margin: 0 }}>Job Description</span>
          <button className="btn ghost sm" onClick={pasteFromClipboard} title="Paste from clipboard">
            <ClipboardPaste size={12} /> Paste
          </button>
        </div>
        <textarea
          className="textarea mono"
          style={{ fontSize: 11.5, minHeight: 74, maxHeight: 160 }}
          placeholder="Paste a job description here, or capture one from your browser with the extension…"
          value={jobDescription}
          onChange={(e) => setJobDescription(e.target.value)}
        />
      </div>

      {tab === 'ats' ? (
        <AtsPanel />
      ) : (
        <>
          <div className="scroll" ref={scrollRef} style={{ padding: 12 }}>
            {chat.length === 0 && !aiStreaming && (
              <div className="empty" style={{ padding: 20 }}>
                <Sparkles size={22} />
                <div style={{ fontWeight: 600, color: 'var(--text)' }}>
                  Tailor your resume with AI
                </div>
                <div style={{ fontSize: 12 }}>
                  Paste a job description above, then pick a quick action or ask
                  anything. The assistant returns an updated LaTeX draft you can
                  apply with one click.
                </div>
                {!settings?.anthropicApiKey && (
                  <span className="chip yellow">Add your API key in Settings</span>
                )}
              </div>
            )}

            {chat.map((m) => (
              <ChatBubble key={m.id} role={m.role} content={m.content} proposed={m.proposedContent} onApply={applyAiDraft} />
            ))}

            {aiStreaming && (
              <ChatBubble role="assistant" content={aiDraft || '…'} streaming />
            )}
          </div>

          {/* Skill quick actions */}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, padding: '8px 12px 0' }}>
            {pinned.map((s) => (
              <button
                key={s.id}
                className="btn sm"
                disabled={aiStreaming || (s.needsJobDescription && !jobDescription.trim())}
                title={
                  s.needsJobDescription && !jobDescription.trim()
                    ? 'Paste a job description first'
                    : s.description
                }
                onClick={() => send(s.id, s.description)}
              >
                {SKILL_ICON[s.id] ?? <Sparkles size={13} />} {s.name}
              </button>
            ))}
            <button
              className="btn sm"
              disabled={aiStreaming}
              onClick={() => setShowAllSkills(true)}
            >
              <LayoutGrid size={13} /> All skills ({skills.length - 1})
            </button>
          </div>

          {showAllSkills && (
            <SkillSheet
              byCategory={byCategory}
              jobDescription={jobDescription}
              onPick={(id, desc) => {
                setShowAllSkills(false)
                send(id, desc)
              }}
              onClose={() => setShowAllSkills(false)}
            />
          )}

          {/* Input */}
          <div style={{ display: 'flex', gap: 8, padding: 12, alignItems: 'flex-end' }}>
            <textarea
              className="textarea"
              style={{ minHeight: 40, maxHeight: 120, fontSize: 12.5 }}
              placeholder="Ask the assistant… (e.g. 'emphasize my Kubernetes work')"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) onSubmit()
              }}
            />
            {aiStreaming ? (
              <button className="btn danger" onClick={cancelAi} title="Stop">
                <StopCircle size={16} />
              </button>
            ) : (
              <button className="btn primary" onClick={onSubmit} disabled={!input.trim()} title="Send (⌘⏎)">
                <Send size={16} />
              </button>
            )}
          </div>
        </>
      )}
    </div>
  )
}

function ChatBubble({
  role,
  content,
  proposed,
  streaming,
  onApply
}: {
  role: 'user' | 'assistant' | 'system'
  content: string
  proposed?: string
  streaming?: boolean
  onApply?: (latex: string) => void
}) {
  const isUser = role === 'user'
  const isSystem = role === 'system'
  // Hide the raw latex block from the chat text; it's applied via button.
  const display = content.replace(/```(?:latex|tex)?\s*\n[\s\S]*?```/gi, '\n_[updated LaTeX draft ready — apply below]_\n')

  return (
    <div
      style={{
        marginBottom: 12,
        display: 'flex',
        justifyContent: isUser ? 'flex-end' : 'flex-start'
      }}
    >
      <div
        style={{
          maxWidth: '92%',
          background: isUser
            ? 'var(--accent-soft)'
            : isSystem
              ? 'rgba(240,115,106,0.1)'
              : 'var(--bg-elev)',
          border: '1px solid var(--border)',
          borderRadius: 10,
          padding: '9px 12px',
          fontSize: 12.5,
          lineHeight: 1.5,
          whiteSpace: 'pre-wrap',
          wordBreak: 'break-word',
          color: isSystem ? 'var(--red)' : 'var(--text)'
        }}
      >
        {display.trim()}
        {streaming && <span className="muted"> ▍</span>}
        {proposed && onApply && (
          <div style={{ marginTop: 8, display: 'flex', gap: 6 }}>
            <button className="btn primary sm" onClick={() => onApply(proposed)}>
              <Check size={13} /> Apply to editor
            </button>
          </div>
        )}
      </div>
    </div>
  )
}


function SkillSheet({
  byCategory,
  jobDescription,
  onPick,
  onClose
}: {
  byCategory: Record<string, ResumeSkill[]>
  jobDescription: string
  onPick: (id: string, description: string) => void
  onClose: () => void
}) {
  const CATEGORY_ORDER = ['optimize', 'strategy', 'documents', 'interview', 'specialized']
  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <div
        className="modal"
        style={{ width: 560 }}
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
          <h3>Resume skills</h3>
          <button className="btn ghost sm" onClick={onClose}>
            <X size={16} />
          </button>
        </div>
        <div style={{ maxHeight: '64vh', overflow: 'auto' }}>
          {CATEGORY_ORDER.filter((c) => byCategory[c]?.length).map((cat) => (
            <div key={cat} style={{ marginBottom: 16 }}>
              <div className="label" style={{ marginBottom: 8 }}>
                {CATEGORY_LABEL[cat] ?? cat}
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                {byCategory[cat].map((s) => {
                  const blocked = s.needsJobDescription && !jobDescription.trim()
                  return (
                    <button
                      key={s.id}
                      className="card"
                      disabled={blocked}
                      title={blocked ? 'Paste a job description first' : s.description}
                      onClick={() => onPick(s.id, s.description)}
                      style={{
                        textAlign: 'left',
                        cursor: blocked ? 'not-allowed' : 'pointer',
                        opacity: blocked ? 0.45 : 1,
                        padding: '10px 12px',
                        display: 'flex',
                        alignItems: 'center',
                        gap: 10
                      }}
                    >
                      <span style={{ color: 'var(--accent)', display: 'flex' }}>
                        {SKILL_ICON[s.id] ?? <Sparkles size={13} />}
                      </span>
                      <span style={{ flex: 1, minWidth: 0 }}>
                        <span style={{ fontSize: 13, fontWeight: 600, display: 'block' }}>
                          {s.name}
                        </span>
                        <span className="muted" style={{ fontSize: 11.5 }}>
                          {s.description}
                        </span>
                      </span>
                      {s.producesResume && (
                        <span className="chip accent" style={{ flexShrink: 0 }}>edits resume</span>
                      )}
                      {blocked && <span className="chip yellow" style={{ flexShrink: 0 }}>needs JD</span>}
                    </button>
                  )
                })}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
