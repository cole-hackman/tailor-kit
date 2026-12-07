import { app } from 'electron'
import { promises as fs } from 'node:fs'
import path from 'node:path'
import type {
  AppSettings,
  CapturedJob,
  JobApplication,
  JobSource,
  JobSyncResult,
  ResumeDoc,
  ResumeVersion,
  Template
} from '../shared/types.js'

/**
 * A tiny JSON-file backed store living in the app's userData directory.
 * Kept dependency-free on purpose so the main process stays lean and the
 * data is trivially inspectable / portable.
 */

interface DbShape {
  resumes: ResumeDoc[]
  versions: ResumeVersion[]
  templates: Template[]
  applications: JobApplication[]
  captures: CapturedJob[]
  listingCache: JobSyncResult | null
  settings: AppSettings
}

export const DEFAULT_JOB_SOURCES: JobSource[] = [
  {
    id: 'simplify-newgrad',
    name: 'Simplify — New Grad Positions',
    enabled: true,
    kind: 'simplify-json',
    repo: 'SimplifyJobs/New-Grad-Positions',
    path: '.github/scripts/listings.json',
    branch: 'dev'
  },
  {
    id: 'speedyapply-swe',
    name: 'SpeedyApply — SWE New Grad',
    enabled: true,
    kind: 'simplify-json',
    repo: 'speedyapply/2025-SWE-College-Jobs',
    path: '.github/scripts/listings.json',
    branch: 'main'
  },
  {
    id: 'vansh-newgrad',
    name: 'vanshb03 — New Grad 2025',
    enabled: false,
    kind: 'simplify-json',
    repo: 'vanshb03/New-Grad-2025',
    path: '.github/scripts/listings.json',
    branch: 'dev'
  }
]

const DEFAULT_SETTINGS: AppSettings = {
  anthropicApiKey: '',
  model: 'claude-sonnet-4-5',
  latexEngine: 'auto',
  enginePath: '',
  theme: 'system',
  jobSources: DEFAULT_JOB_SOURCES,
  bridgeEnabled: true,
  captureToken: ''
}

function dataDir(): string {
  return app.getPath('userData')
}

function dbPath(): string {
  return path.join(dataDir(), 'library.json')
}

let cache: DbShape | null = null

function emptyDb(): DbShape {
  return {
    resumes: [],
    versions: [],
    templates: [],
    applications: [],
    captures: [],
    listingCache: null,
    settings: { ...DEFAULT_SETTINGS }
  }
}

export async function loadDb(): Promise<DbShape> {
  if (cache) return cache
  try {
    const raw = await fs.readFile(dbPath(), 'utf8')
    const parsed = JSON.parse(raw) as Partial<DbShape>
    const mergedSettings = { ...DEFAULT_SETTINGS, ...(parsed.settings ?? {}) }
    if (!mergedSettings.jobSources || mergedSettings.jobSources.length === 0) {
      mergedSettings.jobSources = DEFAULT_JOB_SOURCES
    }
    cache = {
      resumes: parsed.resumes ?? [],
      versions: parsed.versions ?? [],
      templates: parsed.templates ?? [],
      applications: parsed.applications ?? [],
      captures: parsed.captures ?? [],
      listingCache: parsed.listingCache ?? null,
      settings: mergedSettings
    }
  } catch {
    cache = emptyDb()
  }
  return cache
}

let writeQueue: Promise<void> = Promise.resolve()

async function persist(): Promise<void> {
  if (!cache) return
  const snapshot = JSON.stringify(cache, null, 2)
  // Serialize writes to avoid interleaving corrupting the file.
  writeQueue = writeQueue.then(async () => {
    await fs.mkdir(dataDir(), { recursive: true })
    const tmp = dbPath() + '.tmp'
    await fs.writeFile(tmp, snapshot, 'utf8')
    await fs.rename(tmp, dbPath())
  })
  return writeQueue
}

// ---- Resumes ---------------------------------------------------------------

export async function listResumes(): Promise<ResumeDoc[]> {
  const db = await loadDb()
  return [...db.resumes].sort((a, b) => b.updatedAt - a.updatedAt)
}

export async function getResume(id: string): Promise<ResumeDoc | null> {
  const db = await loadDb()
  return db.resumes.find((r) => r.id === id) ?? null
}

export async function saveResume(doc: ResumeDoc): Promise<ResumeDoc> {
  const db = await loadDb()
  const idx = db.resumes.findIndex((r) => r.id === doc.id)
  const next = { ...doc, updatedAt: Date.now() }
  if (idx >= 0) db.resumes[idx] = next
  else db.resumes.push(next)
  await persist()
  return next
}

export async function deleteResume(id: string): Promise<void> {
  const db = await loadDb()
  db.resumes = db.resumes.filter((r) => r.id !== id)
  db.versions = db.versions.filter((v) => v.resumeId !== id)
  await persist()
}

// ---- Versions --------------------------------------------------------------

export async function listVersions(resumeId: string): Promise<ResumeVersion[]> {
  const db = await loadDb()
  return db.versions
    .filter((v) => v.resumeId === resumeId)
    .sort((a, b) => b.createdAt - a.createdAt)
}

export async function saveVersion(v: ResumeVersion): Promise<ResumeVersion> {
  const db = await loadDb()
  db.versions.push(v)
  // Cap history at 50 versions per resume to keep the file bounded.
  const forResume = db.versions
    .filter((x) => x.resumeId === v.resumeId)
    .sort((a, b) => b.createdAt - a.createdAt)
  if (forResume.length > 50) {
    const keep = new Set(forResume.slice(0, 50).map((x) => x.id))
    db.versions = db.versions.filter(
      (x) => x.resumeId !== v.resumeId || keep.has(x.id)
    )
  }
  await persist()
  return v
}

export async function deleteVersion(versionId: string): Promise<void> {
  const db = await loadDb()
  db.versions = db.versions.filter((v) => v.id !== versionId)
  await persist()
}

// ---- Templates -------------------------------------------------------------

export async function listTemplates(): Promise<Template[]> {
  const db = await loadDb()
  return [...db.templates].sort((a, b) => {
    if (a.builtIn !== b.builtIn) return a.builtIn ? -1 : 1
    return a.name.localeCompare(b.name)
  })
}

export async function saveTemplate(tpl: Template): Promise<Template> {
  const db = await loadDb()
  const idx = db.templates.findIndex((t) => t.id === tpl.id)
  const next = { ...tpl, updatedAt: Date.now() }
  if (idx >= 0) db.templates[idx] = next
  else db.templates.push(next)
  await persist()
  return next
}

export async function deleteTemplate(id: string): Promise<void> {
  const db = await loadDb()
  db.templates = db.templates.filter((t) => t.id !== id || t.builtIn)
  await persist()
}

/** Insert built-in templates on first run (idempotent by id). */
export async function ensureBuiltInTemplates(
  builtIns: Template[]
): Promise<void> {
  const db = await loadDb()
  let changed = false
  for (const bt of builtIns) {
    const existing = db.templates.find((t) => t.id === bt.id)
    if (!existing) {
      db.templates.push(bt)
      changed = true
    } else if (existing.builtIn) {
      // Refresh built-in content on upgrade, but keep user's non-built-ins.
      existing.content = bt.content
      existing.description = bt.description
      existing.name = bt.name
      existing.role = bt.role
      changed = true
    }
  }
  if (changed) await persist()
}

// ---- Settings --------------------------------------------------------------

export async function getSettings(): Promise<AppSettings> {
  const db = await loadDb()
  return db.settings
}

export async function saveSettings(
  patch: Partial<AppSettings>
): Promise<AppSettings> {
  const db = await loadDb()
  db.settings = { ...db.settings, ...patch }
  await persist()
  return db.settings
}

// ---- Job applications ------------------------------------------------------

export async function listApplications(): Promise<JobApplication[]> {
  const db = await loadDb()
  return [...db.applications].sort((a, b) => b.updatedAt - a.updatedAt)
}

export async function saveApplication(
  appl: JobApplication
): Promise<JobApplication> {
  const db = await loadDb()
  const idx = db.applications.findIndex((a) => a.id === appl.id)
  const next = { ...appl, updatedAt: Date.now() }
  if (idx >= 0) db.applications[idx] = next
  else db.applications.push(next)
  await persist()
  return next
}

export async function deleteApplication(id: string): Promise<void> {
  const db = await loadDb()
  db.applications = db.applications.filter((a) => a.id !== id)
  await persist()
}

// ---- Job listing cache -----------------------------------------------------

export async function getListingCache(): Promise<JobSyncResult | null> {
  const db = await loadDb()
  return db.listingCache
}

export async function setListingCache(result: JobSyncResult): Promise<void> {
  const db = await loadDb()
  db.listingCache = result
  await persist()
}

// ---- Browser captures ------------------------------------------------------

export async function addCapture(job: CapturedJob): Promise<CapturedJob> {
  const db = await loadDb()
  db.captures.unshift(job)
  if (db.captures.length > 40) db.captures = db.captures.slice(0, 40)
  await persist()
  return job
}

export async function listCaptures(): Promise<CapturedJob[]> {
  const db = await loadDb()
  return [...db.captures].sort((a, b) => b.capturedAt - a.capturedAt)
}

export async function clearCapture(id: string): Promise<void> {
  const db = await loadDb()
  db.captures = db.captures.filter((c) => c.id !== id)
  await persist()
}
