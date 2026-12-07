import { app, BrowserWindow, ipcMain, shell, dialog, nativeTheme } from 'electron'
import { promises as fs } from 'node:fs'
import { randomBytes } from 'node:crypto'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import * as store from './store.js'
import { BUILTIN_TEMPLATES } from './builtins.js'
import { compile, detectEngines } from './latex.js'
import { analyzeAts } from './ats.js'
import { runTailor, cancelTailor, extractLatex } from './ai.js'
import { syncJobListings } from './jobs.js'
import { SKILLS } from './skills.js'
import { buildProfile } from './profile.js'
import { runAutoTailor } from './autoTailor.js'
import {
  startBridge,
  stopBridge,
  isBridgeRunning,
  BRIDGE_PORT
} from './bridge.js'
import type {
  AiTailorRequest,
  CompileRequest,
  JobApplication,
  ResumeDoc,
  ResumeVersion,
  Template
} from '../shared/types.js'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

let mainWindow: BrowserWindow | null = null

/** Kept in sync with settings.captureToken so the bridge always validates
 *  against the current token even after regeneration. */
let bridgeToken = ''

function uid(prefix: string): string {
  return `${prefix}_${Date.now().toString(36)}_${Math.random()
    .toString(36)
    .slice(2, 8)}`
}

function createWindow(): void {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 980,
    minHeight: 640,
    titleBarStyle: 'hiddenInset',
    backgroundColor: '#0f1115',
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.mjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false
    }
  })

  const devUrl = process.env['ELECTRON_RENDERER_URL']
  if (devUrl) {
    mainWindow.loadURL(devUrl)
  } else {
    mainWindow.loadFile(path.join(__dirname, '../renderer/index.html'))
  }

  mainWindow.on('closed', () => {
    mainWindow = null
  })
}

// ---- IPC registration ------------------------------------------------------

function registerIpc(): void {
  // Resumes
  ipcMain.handle('resumes:list', () => store.listResumes())
  ipcMain.handle('resumes:get', (_e, id: string) => store.getResume(id))
  ipcMain.handle('resumes:save', (_e, doc: ResumeDoc) => store.saveResume(doc))
  ipcMain.handle(
    'resumes:create',
    (_e, input: { name: string; role: string; content: string; templateId?: string }) => {
      const now = Date.now()
      const doc: ResumeDoc = {
        id: uid('res'),
        name: input.name,
        role: input.role,
        content: input.content,
        templateId: input.templateId,
        createdAt: now,
        updatedAt: now
      }
      return store.saveResume(doc)
    }
  )
  ipcMain.handle('resumes:delete', (_e, id: string) => store.deleteResume(id))
  ipcMain.handle(
    'resumes:duplicate',
    async (_e, id: string, name: string) => {
      const src = await store.getResume(id)
      if (!src) throw new Error('Resume not found')
      const now = Date.now()
      const copy: ResumeDoc = {
        ...src,
        id: uid('res'),
        name,
        createdAt: now,
        updatedAt: now
      }
      return store.saveResume(copy)
    }
  )

  // Versions
  ipcMain.handle('versions:list', (_e, resumeId: string) =>
    store.listVersions(resumeId)
  )
  ipcMain.handle(
    'versions:save',
    (_e, resumeId: string, content: string, label: string) => {
      const v: ResumeVersion = {
        id: uid('ver'),
        resumeId,
        content,
        label,
        createdAt: Date.now()
      }
      return store.saveVersion(v)
    }
  )
  ipcMain.handle('versions:delete', (_e, versionId: string) =>
    store.deleteVersion(versionId)
  )

  // Templates
  ipcMain.handle('templates:list', () => store.listTemplates())
  ipcMain.handle('templates:save', (_e, tpl: Template) =>
    store.saveTemplate(tpl)
  )
  ipcMain.handle(
    'templates:create',
    (_e, input: { name: string; role: string; description: string; content: string }) => {
      const now = Date.now()
      const tpl: Template = {
        id: uid('tpl'),
        name: input.name,
        role: input.role,
        description: input.description,
        content: input.content,
        builtIn: false,
        createdAt: now,
        updatedAt: now
      }
      return store.saveTemplate(tpl)
    }
  )
  ipcMain.handle('templates:delete', (_e, id: string) =>
    store.deleteTemplate(id)
  )

  // Settings
  ipcMain.handle('settings:get', () => store.getSettings())
  ipcMain.handle('settings:save', async (_e, patch) => {
    const next = await store.saveSettings(patch)
    if (next.theme) {
      nativeTheme.themeSource = next.theme
    }
    bridgeToken = next.captureToken
    if (next.bridgeEnabled && !isBridgeRunning()) await initBridge()
    if (!next.bridgeEnabled && isBridgeRunning()) stopBridge()
    return next
  })

  // LaTeX
  ipcMain.handle('latex:detect', () => detectEngines())
  ipcMain.handle('latex:compile', async (_e, req: CompileRequest) => {
    const settings = await store.getSettings()
    return compile({
      content: req.content,
      engine: req.engine ?? settings.latexEngine,
      enginePath: req.enginePath ?? settings.enginePath
    })
  })
  ipcMain.handle(
    'latex:export',
    async (_e, pdfPath: string, suggestedName: string) => {
      if (!mainWindow) return { saved: false }
      const { canceled, filePath } = await dialog.showSaveDialog(mainWindow, {
        title: 'Export PDF',
        defaultPath: suggestedName.endsWith('.pdf')
          ? suggestedName
          : `${suggestedName}.pdf`,
        filters: [{ name: 'PDF', extensions: ['pdf'] }]
      })
      if (canceled || !filePath) return { saved: false }
      await fs.copyFile(pdfPath, filePath)
      return { saved: true, path: filePath }
    }
  )

  // AI (streaming)
  ipcMain.handle('ai:tailor', async (_e, req: AiTailorRequest) => {
    const requestId = uid('ai')
    // Fire and stream asynchronously; do not await completion here.
    void runTailor(requestId, req, (chunk) => {
      mainWindow?.webContents.send('ai:chunk', { requestId, ...chunk })
    })
    return { requestId }
  })
  ipcMain.handle('ai:cancel', (_e, requestId: string) => {
    cancelTailor(requestId)
  })

  // ATS
  ipcMain.handle(
    'ats:analyze',
    (_e, resumeLatex: string, jobDescription: string) =>
      analyzeAts(resumeLatex, jobDescription)
  )

  // Skills
  ipcMain.handle('skills:list', () => SKILLS)

  // Applications
  ipcMain.handle('apps:list', () => store.listApplications())
  ipcMain.handle('apps:save', (_e, appl: JobApplication) =>
    store.saveApplication(appl)
  )
  ipcMain.handle('apps:create', (_e, input: Partial<JobApplication>) => {
    const now = Date.now()
    const appl: JobApplication = {
      id: uid('app'),
      company: input.company ?? '',
      title: input.title ?? '',
      jobUrl: input.jobUrl ?? '',
      location: input.location ?? '',
      status: input.status ?? 'saved',
      resumeId: input.resumeId,
      versionId: input.versionId,
      notes: input.notes ?? '',
      appliedAt: input.appliedAt,
      compensation: input.compensation ?? '',
      tags: input.tags ?? [],
      listingId: input.listingId,
      createdAt: now,
      updatedAt: now
    }
    return store.saveApplication(appl)
  })
  ipcMain.handle('apps:delete', (_e, id: string) =>
    store.deleteApplication(id)
  )

  // Job listings
  ipcMain.handle('jobs:sync', async () => {
    const settings = await store.getSettings()
    const result = await syncJobListings(settings.jobSources)
    await store.setListingCache(result)
    return result
  })
  ipcMain.handle('jobs:cached', () => store.getListingCache())

  // Browser capture bridge
  ipcMain.handle('captures:list', () => store.listCaptures())
  ipcMain.handle('captures:clear', (_e, id: string) => store.clearCapture(id))
  ipcMain.handle('bridge:info', async () => {
    const settings = await store.getSettings()
    return {
      running: isBridgeRunning(),
      port: BRIDGE_PORT,
      token: settings.captureToken
    }
  })
  ipcMain.handle('bridge:regenerate', async () => {
    const token = randomBytes(18).toString('hex')
    await store.saveSettings({ captureToken: token })
    bridgeToken = token
    return token
  })

  // Misc
  ipcMain.handle('shell:open', (_e, url: string) => shell.openExternal(url))
}

async function ensureCaptureToken(): Promise<void> {
  const settings = await store.getSettings()
  if (!settings.captureToken) {
    const updated = await store.saveSettings({
      captureToken: randomBytes(18).toString('hex')
    })
    bridgeToken = updated.captureToken
  } else {
    bridgeToken = settings.captureToken
  }
}

async function initBridge(): Promise<void> {
  const settings = await store.getSettings()
  if (!settings.bridgeEnabled) return
  startBridge({
    getToken: () => bridgeToken,
    getProfile: async (resumeId) => {
      const resumes = await store.listResumes()
      // Explicit id wins; otherwise the most recently updated resume.
      const doc = resumeId
        ? resumes.find((r) => r.id === resumeId) ?? null
        : resumes[0] ?? null
      return doc ? buildProfile(doc.content, doc.name) : null
    },
    getApplications: async () => {
      const apps = await store.listApplications()
      return apps.map((a) => ({
        company: a.company,
        title: a.title,
        jobUrl: a.jobUrl,
        status: a.status,
        appliedAt: a.appliedAt
      }))
    },
    getResumes: async () => {
      const resumes = await store.listResumes()
      return resumes.map((r) => ({ id: r.id, name: r.name, role: r.role }))
    },
    onCapture: async (job) => {
      await store.addCapture(job)
      mainWindow?.webContents.send('capture:new', job)
      if (mainWindow) {
        if (mainWindow.isMinimized()) mainWindow.restore()
        mainWindow.focus()
      }
      if (job.autoTailor) {
        void runAutoTailor(job, (progress) => {
          mainWindow?.webContents.send('autotailor:progress', progress)
        })
      }
    }
  })
}

// Re-export for AI latex extraction convenience (used by renderer via message text)
export { extractLatex }

app.whenReady().then(async () => {
  await store.ensureBuiltInTemplates(BUILTIN_TEMPLATES)
  await ensureCaptureToken()
  const settings = await store.getSettings()
  nativeTheme.themeSource = settings.theme ?? 'system'
  registerIpc()
  await initBridge()
  createWindow()

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow()
  })
})

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit()
})

app.on('before-quit', () => {
  stopBridge()
})
