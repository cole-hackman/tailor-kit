// Shared types used by both the Electron main process and the React renderer.

export interface ResumeDoc {
  id: string
  name: string
  /** Optional role label used for organizing (e.g. "SWE", "PM"). */
  role: string
  /** LaTeX source. */
  content: string
  /** If this doc was created from a template, the template id it came from. */
  templateId?: string
  createdAt: number
  updatedAt: number
}

export interface Template {
  id: string
  name: string
  role: string
  description: string
  content: string
  /** Built-in templates ship with the app and cannot be deleted. */
  builtIn: boolean
  createdAt: number
  updatedAt: number
}

export interface ResumeVersion {
  id: string
  resumeId: string
  content: string
  /** Short human note, e.g. "Tailored for Stripe Backend role". */
  label: string
  createdAt: number
}

export interface AppSettings {
  anthropicApiKey: string
  model: string
  /** Preferred LaTeX engine: 'auto' | 'tectonic' | 'pdflatex' | 'latexmk' | 'xelatex' */
  latexEngine: LatexEngine
  /** Optional explicit path to the engine binary. */
  enginePath: string
  /** Directory where compiled PDFs are exported by default. */
  theme: 'system' | 'light' | 'dark'
  /** GitHub job-listing sources to sync from. */
  jobSources: JobSource[]
  /** Enable the localhost bridge server for the Chrome extension. */
  bridgeEnabled: boolean
  /** Shared secret the browser extension must present. Auto-generated. */
  captureToken: string
}

/** A job description captured from the browser via the companion extension. */
export interface CapturedJob {
  id: string
  url: string
  title: string
  company: string
  location: string
  /** The job description as Markdown, ready to hand to the LLM. */
  markdown: string
  capturedAt: number
}

// ---- Job tracking ----------------------------------------------------------

export type ApplicationStatus =
  | 'saved'
  | 'applied'
  | 'phone_screen'
  | 'interviewing'
  | 'offer'
  | 'rejected'
  | 'accepted'

export interface JobApplication {
  id: string
  company: string
  title: string
  jobUrl: string
  location: string
  status: ApplicationStatus
  /** The resume this application was tailored from. */
  resumeId?: string
  /** A saved version snapshot representing exactly what was submitted. */
  versionId?: string
  notes: string
  /** ISO-ish millis when the user marked this as applied. */
  appliedAt?: number
  /** Optional salary / comp note. */
  compensation: string
  /** Free-form tags. */
  tags: string[]
  /** If created from a synced listing, the source listing id. */
  listingId?: string
  createdAt: number
  updatedAt: number
}

/** A configurable GitHub-backed source of open job/internship listings. */
export interface JobSource {
  id: string
  name: string
  enabled: boolean
  /**
   * Kind of source:
   *  - 'simplify-json': a repo publishing .github/scripts/listings.json
   *    (SimplifyJobs / vanshb03 / cvrve style)
   *  - 'json-url': any raw URL returning an array of listing objects
   */
  kind: 'simplify-json' | 'json-url'
  /** owner/repo for repo-based sources. */
  repo?: string
  /** Path within the repo (defaults to .github/scripts/listings.json). */
  path?: string
  branch?: string
  /** Direct raw URL for 'json-url' sources. */
  url?: string
}

export interface JobListing {
  id: string
  sourceId: string
  sourceName: string
  company: string
  title: string
  location: string
  url: string
  /** Category/season/role type if provided by the source. */
  category: string
  /** Whether the source still lists it as open/active. */
  active: boolean
  /** Whether it is a sponsorship-restricted role, if known. */
  sponsorship: string
  /** Unix seconds posted date if available. */
  datePosted?: number
}

export interface JobSyncResult {
  listings: JobListing[]
  fetchedAt: number
  errors: { source: string; message: string }[]
}

export type LatexEngine =
  | 'auto'
  | 'tectonic'
  | 'pdflatex'
  | 'latexmk'
  | 'xelatex'

export interface CompileRequest {
  content: string
  engine?: LatexEngine
  enginePath?: string
}

export interface CompileResult {
  ok: boolean
  /** Absolute path to the produced PDF on disk (temp), if successful. */
  pdfPath?: string
  /** PDF bytes as a base64 string for rendering in the renderer. */
  pdfBase64?: string
  log: string
  /** Parsed diagnostics from the LaTeX log. */
  diagnostics: LatexDiagnostic[]
  engineUsed?: string
  durationMs: number
}

export interface LatexDiagnostic {
  severity: 'error' | 'warning'
  message: string
  line?: number
}

export interface EngineInfo {
  engine: string
  path: string
  version: string
  available: boolean
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  /** For assistant messages that produced a resume rewrite. */
  proposedContent?: string
  createdAt: number
}

/** Skill id — see electron/skills.ts for the registry. */
export type AiTask = string

export type SkillCategory =
  | 'optimize'
  | 'strategy'
  | 'documents'
  | 'interview'
  | 'specialized'

export interface ResumeSkill {
  id: string
  name: string
  description: string
  category: SkillCategory
  /** Whether the skill returns an updated LaTeX resume to apply. */
  producesResume: boolean
  /** Whether the skill is only useful with a job description present. */
  needsJobDescription: boolean
  /** Instruction block appended to the system prompt for this request. */
  framework: string
}

export interface AiTailorRequest {
  task: AiTask
  resumeLatex: string
  jobDescription: string
  history: ChatMessage[]
  userMessage: string
  apiKey: string
  model: string
}

export interface AiStreamChunk {
  requestId: string
  delta?: string
  done?: boolean
  error?: string
}

export interface AtsReport {
  score: number
  matchedKeywords: string[]
  missingKeywords: string[]
  jobKeywords: KeywordHit[]
  suggestions: string[]
  wordCount: number
  hardSkills: string[]
  softSkills: string[]
  /** 0-100 structural ATS-friendliness, independent of any job description. */
  formatScore: number
  formatChecks: FormatCheck[]
  /** Bullet-quality findings (weak openers, missing metrics). */
  bulletFindings: BulletFinding[]
  /** JD terms the resume nearly matches — cheapest wins. */
  nearMisses: NearMiss[]
}

export interface KeywordHit {
  keyword: string
  inResume: boolean
  /** Importance derived from the job description. */
  weight: number
  /** How many times it appears in the resume. */
  count: number
  tier: 'critical' | 'important' | 'standard'
}

export interface NearMiss {
  jobTerm: string
  resumeTerm: string
}

export interface FormatCheck {
  id: string
  label: string
  status: 'pass' | 'warn' | 'fail'
  detail: string
}

export interface BulletFinding {
  text: string
  issues: ('weak-opener' | 'no-metric' | 'too-long')[]
  suggestion: string
}

export interface AutoTailorProgress {
  jobId: string
  stage: 'starting' | 'tailoring' | 'saving' | 'done' | 'error'
  message: string
  result?: {
    applicationId: string
    resumeId: string
    versionId: string
    company: string
    title: string
    scoreBefore: number
    scoreAfter: number
  }
  error?: string
}

// The API exposed on window.api via the preload bridge.
export interface ExposedApi {
  // Documents
  listResumes(): Promise<ResumeDoc[]>
  getResume(id: string): Promise<ResumeDoc | null>
  saveResume(doc: ResumeDoc): Promise<ResumeDoc>
  createResume(input: { name: string; role: string; content: string; templateId?: string }): Promise<ResumeDoc>
  deleteResume(id: string): Promise<void>
  duplicateResume(id: string, name: string): Promise<ResumeDoc>

  // Versions
  listVersions(resumeId: string): Promise<ResumeVersion[]>
  saveVersion(resumeId: string, content: string, label: string): Promise<ResumeVersion>
  deleteVersion(versionId: string): Promise<void>

  // Templates
  listTemplates(): Promise<Template[]>
  saveTemplate(tpl: Template): Promise<Template>
  createTemplate(input: { name: string; role: string; description: string; content: string }): Promise<Template>
  deleteTemplate(id: string): Promise<void>

  // Settings
  getSettings(): Promise<AppSettings>
  saveSettings(settings: Partial<AppSettings>): Promise<AppSettings>

  // LaTeX
  detectEngines(): Promise<EngineInfo[]>
  compile(req: CompileRequest): Promise<CompileResult>
  exportPdf(pdfPath: string, suggestedName: string): Promise<{ saved: boolean; path?: string }>

  // AI (streaming via callback)
  aiTailor(req: AiTailorRequest): Promise<{ requestId: string }>
  onAiChunk(cb: (chunk: AiStreamChunk) => void): () => void
  cancelAi(requestId: string): Promise<void>

  // ATS analysis (runs locally, no API needed)
  analyzeAts(resumeLatex: string, jobDescription: string): Promise<AtsReport>

  // Skill library
  listSkills(): Promise<ResumeSkill[]>

  // Job applications
  listApplications(): Promise<JobApplication[]>
  saveApplication(app: JobApplication): Promise<JobApplication>
  createApplication(input: Partial<JobApplication>): Promise<JobApplication>
  deleteApplication(id: string): Promise<void>

  // Job listings sync
  syncJobListings(): Promise<JobSyncResult>
  getCachedListings(): Promise<JobSyncResult | null>

  // Browser capture bridge
  listCaptures(): Promise<CapturedJob[]>
  clearCapture(id: string): Promise<void>
  getBridgeInfo(): Promise<{ running: boolean; port: number; token: string }>
  regenerateToken(): Promise<string>
  onCapture(cb: (job: CapturedJob) => void): () => void
  onAutoTailor(cb: (p: AutoTailorProgress) => void): () => void

  // Misc
  openExternal(url: string): Promise<void>
  platform: string
}
