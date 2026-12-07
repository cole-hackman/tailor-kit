import { create } from 'zustand'
import type {
  AppSettings,
  ResumeSkill,
  AutoTailorProgress,
  AtsReport,
  CapturedJob,
  ChatMessage,
  CompileResult,
  EngineInfo,
  JobApplication,
  JobListing,
  JobSyncResult,
  ResumeDoc,
  Template
} from '../../shared/types'

export type View =
  | 'editor'
  | 'templates'
  | 'applications'
  | 'jobs'
  | 'settings'

interface Toast {
  id: string
  kind: 'info' | 'green' | 'red'
  title: string
  body?: string
}

interface AppState {
  ready: boolean
  view: View
  settings: AppSettings | null
  engines: EngineInfo[]

  resumes: ResumeDoc[]
  activeResumeId: string | null
  editorContent: string
  dirty: boolean

  templates: Template[]
  skills: ResumeSkill[]
  applications: JobApplication[]
  listings: JobListing[]
  listingSync: JobSyncResult | null
  captures: CapturedJob[]

  // Editor workspace state
  compileResult: CompileResult | null
  compiling: boolean
  autoCompile: boolean

  // AI chat
  jobDescription: string
  chat: ChatMessage[]
  aiStreaming: boolean
  aiRequestId: string | null
  aiDraft: string

  // ATS
  atsReport: AtsReport | null

  /** Live auto-tailor run started from the browser extension. */
  autoTailor: AutoTailorProgress | null

  toasts: Toast[]

  // actions
  init(): Promise<void>
  setView(v: View): void
  loadResumes(): Promise<void>
  openResume(id: string): Promise<void>
  setEditorContent(c: string): void
  saveActive(): Promise<void>
  createResume(input: { name: string; role: string; content: string; templateId?: string }): Promise<ResumeDoc>
  deleteResume(id: string): Promise<void>

  loadTemplates(): Promise<void>
  loadApplications(): Promise<void>
  loadCaptures(): Promise<void>

  compileNow(): Promise<void>
  setAutoCompile(v: boolean): void
  exportPdf(): Promise<void>

  setJobDescription(jd: string): void
  runAi(task: import('../../shared/types').AiTask, userMessage: string): Promise<void>
  cancelAi(): Promise<void>
  applyAiDraft(latex: string): void
  clearChat(): void

  analyzeAts(): Promise<void>

  syncListings(): Promise<void>
  loadCachedListings(): Promise<void>

  saveSettings(patch: Partial<AppSettings>): Promise<void>

  pushToast(t: Omit<Toast, 'id'>): void
  dismissToast(id: string): void

  ingestCapture(job: CapturedJob): void
  openTailoredVersion(resumeId: string, versionId: string): Promise<void>
  dismissAutoTailor(): void
}

function uid(): string {
  return Math.random().toString(36).slice(2, 10)
}

export const useApp = create<AppState>((set, get) => ({
  ready: false,
  view: 'editor',
  settings: null,
  engines: [],
  resumes: [],
  activeResumeId: null,
  editorContent: '',
  dirty: false,
  templates: [],
  skills: [],
  applications: [],
  listings: [],
  listingSync: null,
  captures: [],
  compileResult: null,
  compiling: false,
  autoCompile: true,
  jobDescription: '',
  chat: [],
  aiStreaming: false,
  aiRequestId: null,
  aiDraft: '',
  atsReport: null,
  autoTailor: null,
  toasts: [],

  async init() {
    const [settings, engines, resumes, templates, applications, captures, skills] =
      await Promise.all([
        window.api.getSettings(),
        window.api.detectEngines(),
        window.api.listResumes(),
        window.api.listTemplates(),
        window.api.listApplications(),
        window.api.listCaptures(),
        window.api.listSkills()
      ])
    set({ settings, engines, resumes, templates, applications, captures, skills, ready: true })
    if (resumes.length > 0) {
      await get().openResume(resumes[0].id)
    }
    get().loadCachedListings()

    // Wire live streaming + capture events once.
    window.api.onAiChunk((chunk) => {
      const st = get()
      if (chunk.requestId !== st.aiRequestId) return
      if (chunk.error) {
        set({
          aiStreaming: false,
          chat: [
            ...st.chat,
            {
              id: uid(),
              role: 'system',
              content: `⚠️ ${chunk.error}`,
              createdAt: Date.now()
            }
          ]
        })
        return
      }
      if (chunk.delta) {
        set({ aiDraft: st.aiDraft + chunk.delta })
      }
      if (chunk.done) {
        const draft = get().aiDraft
        const proposed = extractLatexClient(draft)
        set({
          aiStreaming: false,
          aiRequestId: null,
          aiDraft: '',
          chat: [
            ...get().chat,
            {
              id: uid(),
              role: 'assistant',
              content: draft,
              proposedContent: proposed,
              createdAt: Date.now()
            }
          ]
        })
      }
    })

    window.api.onCapture((job) => get().ingestCapture(job))

    window.api.onAutoTailor((p) => {
      set({ autoTailor: p })
      if (p.stage === 'done') {
        void get().loadApplications()
        get().pushToast({
          kind: 'green',
          title: 'Auto-tailored & tracked',
          body: p.message
        })
      } else if (p.stage === 'error') {
        get().pushToast({ kind: 'red', title: p.message, body: p.error })
      }
    })
  },

  setView(v) {
    set({ view: v })
  },

  async loadResumes() {
    set({ resumes: await window.api.listResumes() })
  },

  async openResume(id) {
    const doc = await window.api.getResume(id)
    if (!doc) return
    set({
      activeResumeId: id,
      editorContent: doc.content,
      dirty: false,
      compileResult: null,
      atsReport: null,
      view: 'editor'
    })
    if (get().autoCompile) void get().compileNow()
  },

  setEditorContent(c) {
    set({ editorContent: c, dirty: true })
  },

  async saveActive() {
    const { activeResumeId, editorContent, resumes } = get()
    if (!activeResumeId) return
    const doc = resumes.find((r) => r.id === activeResumeId)
    if (!doc) return
    const saved = await window.api.saveResume({ ...doc, content: editorContent })
    set({
      dirty: false,
      resumes: resumes.map((r) => (r.id === saved.id ? saved : r))
    })
  },

  async createResume(input) {
    const doc = await window.api.createResume(input)
    await get().loadResumes()
    await get().openResume(doc.id)
    return doc
  },

  async deleteResume(id) {
    await window.api.deleteResume(id)
    await get().loadResumes()
    const remaining = get().resumes
    if (get().activeResumeId === id) {
      if (remaining.length) await get().openResume(remaining[0].id)
      else set({ activeResumeId: null, editorContent: '' })
    }
  },

  async loadTemplates() {
    set({ templates: await window.api.listTemplates() })
  },

  async loadApplications() {
    set({ applications: await window.api.listApplications() })
  },

  async loadCaptures() {
    set({ captures: await window.api.listCaptures() })
  },

  async compileNow() {
    const { editorContent } = get()
    if (!editorContent.trim()) return
    set({ compiling: true })
    try {
      const result = await window.api.compile({ content: editorContent })
      set({ compileResult: result, compiling: false })
      if (!result.ok) {
        // keep quiet in-panel; errors are shown in the log tab
      }
    } catch (err) {
      set({
        compiling: false,
        compileResult: {
          ok: false,
          log: String(err),
          diagnostics: [{ severity: 'error', message: String(err) }],
          durationMs: 0
        }
      })
    }
  },

  setAutoCompile(v) {
    set({ autoCompile: v })
  },

  async exportPdf() {
    const { compileResult, resumes, activeResumeId } = get()
    if (!compileResult?.ok || !compileResult.pdfPath) {
      await get().compileNow()
    }
    const cr = get().compileResult
    if (!cr?.ok || !cr.pdfPath) {
      get().pushToast({ kind: 'red', title: 'Compile first', body: 'Fix compile errors before exporting.' })
      return
    }
    const name = resumes.find((r) => r.id === activeResumeId)?.name ?? 'resume'
    const res = await window.api.exportPdf(cr.pdfPath, name)
    if (res.saved) {
      get().pushToast({ kind: 'green', title: 'Exported PDF', body: res.path })
    }
  },

  setJobDescription(jd) {
    set({ jobDescription: jd })
  },

  async runAi(task, userMessage) {
    const st = get()
    if (!st.settings?.anthropicApiKey) {
      get().pushToast({
        kind: 'red',
        title: 'API key required',
        body: 'Add your Anthropic API key in Settings to use the AI assistant.'
      })
      set({ view: 'settings' })
      return
    }
    const userMsg: ChatMessage = {
      id: uid(),
      role: 'user',
      content: userMessage || `(${task})`,
      createdAt: Date.now()
    }
    set({ chat: [...st.chat, userMsg], aiStreaming: true, aiDraft: '' })
    const { requestId } = await window.api.aiTailor({
      task,
      resumeLatex: st.editorContent,
      jobDescription: st.jobDescription,
      history: st.chat,
      userMessage,
      apiKey: st.settings.anthropicApiKey,
      model: st.settings.model
    })
    set({ aiRequestId: requestId })
  },

  async cancelAi() {
    const id = get().aiRequestId
    if (id) await window.api.cancelAi(id)
    set({ aiStreaming: false, aiRequestId: null, aiDraft: '' })
  },

  applyAiDraft(latex) {
    set({ editorContent: latex, dirty: true })
    void get().saveActive()
    if (get().autoCompile) void get().compileNow()
    get().pushToast({ kind: 'green', title: 'Applied AI draft' })
  },

  clearChat() {
    set({ chat: [] })
  },

  async analyzeAts() {
    const { editorContent, jobDescription } = get()
    if (!jobDescription.trim()) {
      get().pushToast({ kind: 'info', title: 'Paste a job description first' })
      return
    }
    const report = await window.api.analyzeAts(editorContent, jobDescription)
    set({ atsReport: report })
  },

  async syncListings() {
    get().pushToast({ kind: 'info', title: 'Syncing job listings…' })
    const result = await window.api.syncJobListings()
    set({ listings: result.listings, listingSync: result })
    get().pushToast({
      kind: 'green',
      title: `Synced ${result.listings.length} listings`,
      body: result.errors.length ? `${result.errors.length} source(s) failed` : undefined
    })
  },

  async loadCachedListings() {
    const cached = await window.api.getCachedListings()
    if (cached) set({ listings: cached.listings, listingSync: cached })
  },

  async saveSettings(patch) {
    const next = await window.api.saveSettings(patch)
    set({ settings: next })
    if ('latexEngine' in patch || 'enginePath' in patch) {
      set({ engines: await window.api.detectEngines() })
    }
  },

  pushToast(t) {
    const id = uid()
    set({ toasts: [...get().toasts, { ...t, id }] })
    setTimeout(() => get().dismissToast(id), 5000)
  },

  dismissToast(id) {
    set({ toasts: get().toasts.filter((t) => t.id !== id) })
  },

  async openTailoredVersion(resumeId, versionId) {
    await get().openResume(resumeId)
    const versions = await window.api.listVersions(resumeId)
    const v = versions.find((x) => x.id === versionId)
    if (v) {
      // Load the tailored snapshot into the editor without touching the master.
      set({ editorContent: v.content, dirty: false, view: 'editor' })
      if (get().autoCompile) void get().compileNow()
    }
  },

  dismissAutoTailor() {
    set({ autoTailor: null })
  },

  ingestCapture(job) {
    set({
      captures: [job, ...get().captures.filter((c) => c.id !== job.id)],
      jobDescription: job.markdown
    })
    get().pushToast({
      kind: 'green',
      title: 'Job captured from browser',
      body: `${job.title || 'Job'}${job.company ? ' · ' + job.company : ''}`
    })
  }
}))

/** Client-side mirror of the LaTeX extractor for immediate use. */
export function extractLatexClient(text: string): string | undefined {
  const re = /```(?:latex|tex)?\s*\n([\s\S]*?)```/gi
  let match: RegExpExecArray | null
  let last: string | undefined
  while ((match = re.exec(text)) !== null) {
    const body = match[1].trim()
    if (body.includes('\\documentclass') || body.includes('\\begin{document}')) {
      last = body
    } else if (!last) {
      last = body
    }
  }
  return last
}
