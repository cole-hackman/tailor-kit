import { app } from 'electron'
import { spawn, execFile } from 'node:child_process'
import { promises as fs } from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import type {
  CompileRequest,
  CompileResult,
  EngineInfo,
  LatexDiagnostic,
  LatexEngine
} from '../shared/types.js'

const execFileAsync = (cmd: string, args: string[]): Promise<string> =>
  new Promise((resolve, reject) => {
    execFile(cmd, args, { timeout: 8000 }, (err, stdout, stderr) => {
      if (err) reject(err)
      else resolve(stdout || stderr)
    })
  })

/**
 * On macOS a GUI app does not inherit the user's shell PATH, so common
 * TeX install locations must be probed explicitly.
 */
const EXTRA_PATHS = [
  '/Library/TeX/texbin',
  '/usr/local/bin',
  '/opt/homebrew/bin',
  '/usr/local/texlive/2024/bin/universal-darwin',
  '/usr/local/texlive/2023/bin/universal-darwin',
  path.join(os.homedir(), '.cargo/bin'),
  path.join(os.homedir(), 'bin')
]

function augmentedEnv(): NodeJS.ProcessEnv {
  const existing = process.env.PATH ?? ''
  const parts = existing.split(path.delimiter)
  for (const p of EXTRA_PATHS) if (!parts.includes(p)) parts.push(p)
  return { ...process.env, PATH: parts.join(path.delimiter) }
}

interface EngineSpec {
  engine: Exclude<LatexEngine, 'auto'>
  bin: string
  versionArgs: string[]
  /** Build argv for compiling `file` inside `dir` to a PDF. */
  compileArgs: (file: string, dir: string) => string[]
}

const ENGINE_SPECS: EngineSpec[] = [
  {
    engine: 'tectonic',
    bin: 'tectonic',
    versionArgs: ['--version'],
    compileArgs: (file, dir) => [
      '--keep-logs',
      '--synctex',
      '--outdir',
      dir,
      file
    ]
  },
  {
    engine: 'latexmk',
    bin: 'latexmk',
    versionArgs: ['--version'],
    compileArgs: (file, dir) => [
      '-pdf',
      '-interaction=nonstopmode',
      '-halt-on-error',
      '-file-line-error',
      `-outdir=${dir}`,
      file
    ]
  },
  {
    engine: 'pdflatex',
    bin: 'pdflatex',
    versionArgs: ['--version'],
    compileArgs: (file, dir) => [
      '-interaction=nonstopmode',
      '-halt-on-error',
      '-file-line-error',
      `-output-directory=${dir}`,
      file
    ]
  },
  {
    engine: 'xelatex',
    bin: 'xelatex',
    versionArgs: ['--version'],
    compileArgs: (file, dir) => [
      '-interaction=nonstopmode',
      '-halt-on-error',
      '-file-line-error',
      `-output-directory=${dir}`,
      file
    ]
  }
]

async function resolveBin(bin: string): Promise<string | null> {
  const env = augmentedEnv()
  const dirs = (env.PATH ?? '').split(path.delimiter)
  for (const dir of dirs) {
    const full = path.join(dir, bin)
    try {
      await fs.access(full, fs.constants.X_OK)
      return full
    } catch {
      /* keep looking */
    }
  }
  return null
}

export async function detectEngines(): Promise<EngineInfo[]> {
  const results: EngineInfo[] = []
  for (const spec of ENGINE_SPECS) {
    const resolved = await resolveBin(spec.bin)
    if (!resolved) {
      results.push({
        engine: spec.engine,
        path: '',
        version: '',
        available: false
      })
      continue
    }
    let version = ''
    try {
      const out = await execFileAsync(resolved, spec.versionArgs)
      version = out.split('\n')[0]?.trim() ?? ''
    } catch {
      version = 'installed'
    }
    results.push({
      engine: spec.engine,
      path: resolved,
      version,
      available: true
    })
  }
  return results
}

async function pickEngine(
  preferred: LatexEngine,
  explicitPath?: string
): Promise<{ spec: EngineSpec; bin: string } | null> {
  const order =
    preferred === 'auto'
      ? ENGINE_SPECS
      : [
          ...ENGINE_SPECS.filter((s) => s.engine === preferred),
          ...ENGINE_SPECS.filter((s) => s.engine !== preferred)
        ]

  for (const spec of order) {
    if (
      explicitPath &&
      preferred === spec.engine &&
      (await fileExists(explicitPath))
    ) {
      return { spec, bin: explicitPath }
    }
    const resolved = await resolveBin(spec.bin)
    if (resolved) return { spec, bin: resolved }
  }
  return null
}

async function fileExists(p: string): Promise<boolean> {
  try {
    await fs.access(p)
    return true
  } catch {
    return false
  }
}

/** Extract error/warning diagnostics from a LaTeX log. */
export function parseLog(log: string): LatexDiagnostic[] {
  const diagnostics: LatexDiagnostic[] = []
  const lines = log.split('\n')

  for (const line of lines) {
    // file:line: message  (from -file-line-error)
    const fileLine = line.match(/^(?:.*?):(\d+):\s*(.*)$/)
    if (fileLine && /error/i.test(line) === false && /:\d+:/.test(line)) {
      diagnostics.push({
        severity: 'error',
        message: fileLine[2].trim(),
        line: Number(fileLine[1])
      })
      continue
    }
    // ! LaTeX Error: ...
    const bang = line.match(/^!\s*(.*)$/)
    if (bang) {
      diagnostics.push({ severity: 'error', message: bang[1].trim() })
      continue
    }
    const warn = line.match(/^(?:LaTeX|Package)\s.*Warning:\s*(.*)$/)
    if (warn) {
      diagnostics.push({ severity: 'warning', message: warn[1].trim() })
    }
    const overfull = line.match(/^(Overfull|Underfull)\s+\\[hv]box.*$/)
    if (overfull) {
      diagnostics.push({ severity: 'warning', message: line.trim() })
    }
  }
  // De-dup identical messages.
  const seen = new Set<string>()
  return diagnostics.filter((d) => {
    const key = `${d.severity}:${d.line ?? ''}:${d.message}`
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })
}

function runProcess(
  bin: string,
  args: string[],
  cwd: string
): Promise<{ code: number; out: string }> {
  return new Promise((resolve) => {
    const child = spawn(bin, args, {
      cwd,
      env: augmentedEnv()
    })
    let out = ''
    child.stdout.on('data', (d) => (out += d.toString()))
    child.stderr.on('data', (d) => (out += d.toString()))
    // Feed a newline so a stray prompt cannot hang the compile.
    child.stdin.end('\n')
    child.on('error', (err) => {
      out += `\n[spawn error] ${String(err)}`
      resolve({ code: -1, out })
    })
    child.on('close', (code) => resolve({ code: code ?? -1, out }))
  })
}

export async function compile(req: CompileRequest): Promise<CompileResult> {
  const started = Date.now()
  const picked = await pickEngine(req.engine ?? 'auto', req.enginePath)

  if (!picked) {
    return {
      ok: false,
      log:
        'No LaTeX engine found.\n\n' +
        'Install one of the following, then reopen the app:\n' +
        '  • Tectonic (recommended):  brew install tectonic\n' +
        '  • BasicTeX (pdflatex):     brew install --cask basictex\n' +
        '  • MacTeX (full):           brew install --cask mactex-no-gui\n',
      diagnostics: [
        {
          severity: 'error',
          message: 'No LaTeX engine detected on this machine.'
        }
      ],
      durationMs: Date.now() - started
    }
  }

  const workRoot = path.join(app.getPath('temp'), 'latex-resume-studio')
  const workDir = await fs.mkdtemp(path.join(workRoot, 'build-')).catch(
    async () => {
      await fs.mkdir(workRoot, { recursive: true })
      return fs.mkdtemp(path.join(workRoot, 'build-'))
    }
  )

  const texFile = path.join(workDir, 'resume.tex')
  await fs.writeFile(texFile, req.content, 'utf8')

  const args = picked.spec.compileArgs('resume.tex', workDir)
  // latexmk / *latex may need two passes for refs; run twice for non-tectonic.
  const passes = picked.spec.engine === 'tectonic' ? 1 : 2
  let combinedOut = ''
  let lastCode = 0
  for (let i = 0; i < passes; i++) {
    const { code, out } = await runProcess(picked.bin, args, workDir)
    combinedOut += out
    lastCode = code
    if (code !== 0) break
  }

  // Try to read the .log for richer diagnostics.
  let logText = combinedOut
  try {
    const logFile = path.join(workDir, 'resume.log')
    const fileLog = await fs.readFile(logFile, 'utf8')
    logText = fileLog + '\n' + combinedOut
  } catch {
    /* stdout is our only log */
  }

  const pdfPath = path.join(workDir, 'resume.pdf')
  const producedPdf = await fileExists(pdfPath)

  if (!producedPdf || lastCode !== 0) {
    return {
      ok: false,
      log: logText,
      diagnostics: parseLog(logText),
      engineUsed: picked.spec.engine,
      durationMs: Date.now() - started
    }
  }

  const pdfBytes = await fs.readFile(pdfPath)
  return {
    ok: true,
    pdfPath,
    pdfBase64: pdfBytes.toString('base64'),
    log: logText,
    diagnostics: parseLog(logText),
    engineUsed: picked.spec.engine,
    durationMs: Date.now() - started
  }
}
