import http from 'node:http'
import type { CapturedJob } from '../shared/types.js'

/**
 * A tiny localhost-only HTTP server that the companion Chrome extension talks
 * to. It lets the browser push a job description (as Markdown) + URL straight
 * into the app. Bound to 127.0.0.1 and protected by a shared token so other
 * sites/apps on the machine can't post to it.
 */

export const BRIDGE_PORT = 47615

/** A capture may optionally request the full auto-tailor pipeline. */
export type CaptureRequest = CapturedJob & {
  autoTailor?: boolean
  resumeId?: string
}

type OnCapture = (job: CaptureRequest) => void

let server: http.Server | null = null

function uid(): string {
  return `cap_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`
}

function setCors(res: http.ServerResponse): void {
  res.setHeader('Access-Control-Allow-Origin', '*')
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
  res.setHeader(
    'Access-Control-Allow-Headers',
    'Content-Type, X-Capture-Token'
  )
}

function readBody(req: http.IncomingMessage): Promise<string> {
  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = []
    let size = 0
    req.on('data', (c: Buffer) => {
      size += c.length
      if (size > 2_000_000) {
        reject(new Error('payload too large'))
        req.destroy()
        return
      }
      chunks.push(c)
    })
    req.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')))
    req.on('error', reject)
  })
}

/** Autofill profile the extension writes into application forms. */
export interface AutofillProfile {
  firstName: string
  lastName: string
  fullName: string
  email: string
  phone: string
  location: string
  city: string
  state: string
  linkedin: string
  github: string
  website: string
  school: string
  degree: string
  gradDate: string
  currentCompany: string
  currentTitle: string
  /** Most recent roles, newest first. */
  experience: {
    title: string
    company: string
    location: string
    dates: string
    startDate: string
    endDate: string
    description: string
  }[]
  skills: string
  resumeName: string
}

interface BridgeDeps {
  getToken: () => string
  onCapture: OnCapture
  /** Autofill data for the currently selected resume (or a named one). */
  getProfile: (resumeId?: string) => Promise<AutofillProfile | null>
  /** Tracked applications, for "already applied" detection. */
  getApplications: () => Promise<
    { company: string; title: string; jobUrl: string; status: string; appliedAt?: number }[]
  >
  /** All resumes, so the extension can offer a picker. */
  getResumes: () => Promise<{ id: string; name: string; role: string }[]>
}

function authorized(req: http.IncomingMessage, token: string): boolean {
  const provided = req.headers['x-capture-token']
  return Boolean(provided) && provided === token
}

function sendJson(res: http.ServerResponse, code: number, body: unknown): void {
  res.writeHead(code, { 'Content-Type': 'application/json' })
  res.end(JSON.stringify(body))
}

export function startBridge(deps: BridgeDeps): void {
  if (server) return
  server = http.createServer(async (req, res) => {
    setCors(res)

    if (req.method === 'OPTIONS') {
      res.writeHead(204)
      res.end()
      return
    }

    const url = new URL(req.url ?? '/', `http://127.0.0.1:${BRIDGE_PORT}`)

    // Health check — used by the extension to show "connected".
    if (req.method === 'GET' && url.pathname === '/ping') {
      res.writeHead(200, { 'Content-Type': 'application/json' })
      res.end(
        JSON.stringify({ app: 'latex-resume-studio', ok: true, version: 1 })
      )
      return
    }

    // Autofill profile for the extension's form filler. Token-protected —
    // this returns personal data (name, email, phone, history).
    if (req.method === 'GET' && url.pathname === '/profile') {
      if (!authorized(req, deps.getToken())) {
        sendJson(res, 401, { ok: false, error: 'invalid token' })
        return
      }
      try {
        const resumeId = url.searchParams.get('resumeId') ?? undefined
        const profile = await deps.getProfile(resumeId)
        if (!profile) {
          sendJson(res, 404, { ok: false, error: 'no resume available' })
          return
        }
        sendJson(res, 200, { ok: true, profile })
      } catch (err) {
        sendJson(res, 500, {
          ok: false,
          error: err instanceof Error ? err.message : 'profile error'
        })
      }
      return
    }

    // Tracked applications, so the extension can flag jobs already applied to.
    if (req.method === 'GET' && url.pathname === '/applications') {
      if (!authorized(req, deps.getToken())) {
        sendJson(res, 401, { ok: false, error: 'invalid token' })
        return
      }
      try {
        sendJson(res, 200, { ok: true, applications: await deps.getApplications() })
      } catch {
        sendJson(res, 500, { ok: false, error: 'applications error' })
      }
      return
    }

    // Resume list, for the extension's resume picker.
    if (req.method === 'GET' && url.pathname === '/resumes') {
      if (!authorized(req, deps.getToken())) {
        sendJson(res, 401, { ok: false, error: 'invalid token' })
        return
      }
      try {
        sendJson(res, 200, { ok: true, resumes: await deps.getResumes() })
      } catch {
        sendJson(res, 500, { ok: false, error: 'resumes error' })
      }
      return
    }

    if (req.method === 'POST' && url.pathname === '/capture') {
      const token = req.headers['x-capture-token']
      if (!token || token !== deps.getToken()) {
        res.writeHead(401, { 'Content-Type': 'application/json' })
        res.end(JSON.stringify({ ok: false, error: 'invalid token' }))
        return
      }
      try {
        const raw = await readBody(req)
        const body = JSON.parse(raw) as Partial<CaptureRequest>
        const job: CaptureRequest = {
          id: uid(),
          url: (body.url ?? '').toString(),
          title: (body.title ?? '').toString().slice(0, 300),
          company: (body.company ?? '').toString().slice(0, 200),
          location: (body.location ?? '').toString().slice(0, 200),
          markdown: (body.markdown ?? '').toString().slice(0, 200_000),
          capturedAt: Date.now(),
          autoTailor: body.autoTailor === true,
          resumeId: body.resumeId ? String(body.resumeId) : undefined
        }
        deps.onCapture(job)
        // Respond immediately — tailoring runs in the app and can take a while,
        // so the popup shouldn't hold the connection open waiting for it.
        res.writeHead(job.autoTailor ? 202 : 200, {
          'Content-Type': 'application/json'
        })
        res.end(
          JSON.stringify({
            ok: true,
            id: job.id,
            autoTailor: Boolean(job.autoTailor)
          })
        )
      } catch (err) {
        res.writeHead(400, { 'Content-Type': 'application/json' })
        res.end(
          JSON.stringify({
            ok: false,
            error: err instanceof Error ? err.message : 'bad request'
          })
        )
      }
      return
    }

    res.writeHead(404, { 'Content-Type': 'application/json' })
    res.end(JSON.stringify({ ok: false, error: 'not found' }))
  })

  server.on('error', (err) => {
    // Most likely EADDRINUSE — another instance already owns the port.
    console.error('[bridge] server error:', err)
  })

  server.listen(BRIDGE_PORT, '127.0.0.1')
}

export function stopBridge(): void {
  server?.close()
  server = null
}

export function isBridgeRunning(): boolean {
  return server !== null && server.listening
}
