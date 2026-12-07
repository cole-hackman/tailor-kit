import Anthropic from '@anthropic-ai/sdk'
import type { AiTailorRequest } from '../shared/types.js'
import { getSkill } from './skills.js'

type Emit = (chunk: { delta?: string; done?: boolean; error?: string }) => void

const activeStreams = new Map<string, AbortController>()

const SYSTEM_PROMPT = `You are an expert technical resume writer and career coach who is also fluent in LaTeX.

You help the user tailor their LaTeX resume to specific job descriptions and optimize it for Applicant Tracking Systems (ATS).

Core rules:
- NEVER fabricate experience, employers, titles, dates, degrees, or metrics. Only rephrase, reorder, and emphasize what the user already has. If you suggest adding a skill or keyword, only do so when it is plausibly true given their existing content, and flag it clearly.
- Optimize for ATS: mirror the exact terminology and hard skills from the job description where the user genuinely has them; prefer standard section headings; avoid tables/columns/graphics that ATS parsers choke on; spell out acronyms once.
- Write strong, quantified, action-verb bullet points (Verb + what + impact/metric). Trim filler and weak phrasing.
- Preserve the user's LaTeX structure and packages. Keep it compilable. Do not switch document classes or introduce packages that aren't already used unless necessary, and keep changes minimal and surgical.

When the user asks you to rewrite or tailor the resume, you MUST return the COMPLETE updated LaTeX document inside a single fenced code block:
\`\`\`latex
<full document>
\`\`\`
Before or after the code block, briefly (a few bullet points) summarize the concrete changes you made and call out anything the user should verify. If you are only answering a question and NOT changing the resume, do not include a latex code block.`

function taskPreamble(task: string): string {
  const skill = getSkill(task) ?? getSkill('freeform')!
  return `TASK — ${skill.name}: ${skill.description}\n\n${skill.framework}`
}

function buildUserContent(req: AiTailorRequest): string {
  const parts: string[] = []
  parts.push(taskPreamble(req.task))
  if (req.jobDescription.trim()) {
    parts.push('\n=== JOB DESCRIPTION ===\n' + req.jobDescription.trim())
  }
  parts.push('\n=== CURRENT RESUME (LaTeX) ===\n' + req.resumeLatex)
  if (req.userMessage.trim()) {
    parts.push('\n=== USER MESSAGE ===\n' + req.userMessage.trim())
  }
  return parts.join('\n')
}

export async function runTailor(
  requestId: string,
  req: AiTailorRequest,
  emit: Emit
): Promise<void> {
  if (!req.apiKey) {
    emit({ error: 'No Anthropic API key set. Add one in Settings.' })
    emit({ done: true })
    return
  }

  const client = new Anthropic({ apiKey: req.apiKey })
  const abort = new AbortController()
  activeStreams.set(requestId, abort)

  // Only include prior turns of conversation (not the current message, which
  // is embedded with full resume context in buildUserContent).
  const history = req.history
    .filter((m) => m.role === 'user' || m.role === 'assistant')
    .slice(-8)
    .map((m) => ({
      role: m.role as 'user' | 'assistant',
      content: m.content
    }))

  try {
    const stream = await client.messages.stream(
      {
        model: req.model || 'claude-sonnet-4-5',
        max_tokens: 8000,
        system: SYSTEM_PROMPT,
        messages: [
          ...history,
          { role: 'user', content: buildUserContent(req) }
        ]
      },
      { signal: abort.signal }
    )

    stream.on('text', (delta) => emit({ delta }))

    await stream.finalMessage()
    emit({ done: true })
  } catch (err: unknown) {
    const message =
      err instanceof Error ? err.message : 'Unexpected AI error.'
    if (!abort.signal.aborted) emit({ error: message })
    emit({ done: true })
  } finally {
    activeStreams.delete(requestId)
  }
}

export function cancelTailor(requestId: string): void {
  const ctrl = activeStreams.get(requestId)
  if (ctrl) {
    ctrl.abort()
    activeStreams.delete(requestId)
  }
}

/** Pull the last ```latex fenced block out of an assistant message, if any. */
export function extractLatex(text: string): string | undefined {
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
