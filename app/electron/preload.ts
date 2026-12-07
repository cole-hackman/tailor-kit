import { contextBridge, ipcRenderer } from 'electron'
import type {
  AiStreamChunk,
  AutoTailorProgress,
  CapturedJob,
  ExposedApi
} from '../shared/types.js'

const api: ExposedApi = {
  // Documents
  listResumes: () => ipcRenderer.invoke('resumes:list'),
  getResume: (id) => ipcRenderer.invoke('resumes:get', id),
  saveResume: (doc) => ipcRenderer.invoke('resumes:save', doc),
  createResume: (input) => ipcRenderer.invoke('resumes:create', input),
  deleteResume: (id) => ipcRenderer.invoke('resumes:delete', id),
  duplicateResume: (id, name) =>
    ipcRenderer.invoke('resumes:duplicate', id, name),

  // Versions
  listVersions: (resumeId) => ipcRenderer.invoke('versions:list', resumeId),
  saveVersion: (resumeId, content, label) =>
    ipcRenderer.invoke('versions:save', resumeId, content, label),
  deleteVersion: (versionId) =>
    ipcRenderer.invoke('versions:delete', versionId),

  // Templates
  listTemplates: () => ipcRenderer.invoke('templates:list'),
  saveTemplate: (tpl) => ipcRenderer.invoke('templates:save', tpl),
  createTemplate: (input) => ipcRenderer.invoke('templates:create', input),
  deleteTemplate: (id) => ipcRenderer.invoke('templates:delete', id),

  // Settings
  getSettings: () => ipcRenderer.invoke('settings:get'),
  saveSettings: (settings) => ipcRenderer.invoke('settings:save', settings),

  // LaTeX
  detectEngines: () => ipcRenderer.invoke('latex:detect'),
  compile: (req) => ipcRenderer.invoke('latex:compile', req),
  exportPdf: (pdfPath, suggestedName) =>
    ipcRenderer.invoke('latex:export', pdfPath, suggestedName),

  // AI
  aiTailor: (req) => ipcRenderer.invoke('ai:tailor', req),
  onAiChunk: (cb) => {
    const listener = (_e: unknown, chunk: AiStreamChunk) => cb(chunk)
    ipcRenderer.on('ai:chunk', listener)
    return () => ipcRenderer.removeListener('ai:chunk', listener)
  },
  cancelAi: (requestId) => ipcRenderer.invoke('ai:cancel', requestId),

  // ATS
  analyzeAts: (resumeLatex, jobDescription) =>
    ipcRenderer.invoke('ats:analyze', resumeLatex, jobDescription),

  // Skills
  listSkills: () => ipcRenderer.invoke('skills:list'),

  // Applications
  listApplications: () => ipcRenderer.invoke('apps:list'),
  saveApplication: (app) => ipcRenderer.invoke('apps:save', app),
  createApplication: (input) => ipcRenderer.invoke('apps:create', input),
  deleteApplication: (id) => ipcRenderer.invoke('apps:delete', id),

  // Job listings
  syncJobListings: () => ipcRenderer.invoke('jobs:sync'),
  getCachedListings: () => ipcRenderer.invoke('jobs:cached'),

  // Browser capture bridge
  listCaptures: () => ipcRenderer.invoke('captures:list'),
  clearCapture: (id) => ipcRenderer.invoke('captures:clear', id),
  getBridgeInfo: () => ipcRenderer.invoke('bridge:info'),
  regenerateToken: () => ipcRenderer.invoke('bridge:regenerate'),
  onAutoTailor: (cb) => {
    const listener = (_e: unknown, p: AutoTailorProgress) => cb(p)
    ipcRenderer.on('autotailor:progress', listener)
    return () => ipcRenderer.removeListener('autotailor:progress', listener)
  },
  onCapture: (cb) => {
    const listener = (_e: unknown, job: CapturedJob) => cb(job)
    ipcRenderer.on('capture:new', listener)
    return () => ipcRenderer.removeListener('capture:new', listener)
  },

  // Misc
  openExternal: (url) => ipcRenderer.invoke('shell:open', url),
  platform: process.platform
}

contextBridge.exposeInMainWorld('api', api)
