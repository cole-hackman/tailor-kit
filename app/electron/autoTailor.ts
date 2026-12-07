import * as store from './store.js'
import { runTailor, extractLatex } from './ai.js'
import { analyzeAts } from './ats.js'
import type {
  AutoTailorProgress,
  CapturedJob,
  JobApplication,
  ResumeVersion
} from '../shared/types.js'

/**
 * One-click auto-tailor: take a job captured in the browser, tailor the chosen
 * resume to it, snapshot the result as a version, and open a tracked
 * application linked to that exact snapshot.
 *
 * The master resume is never modified — the tailored output lands as a version,
 * so the application record points at precisely what would be submitted.
 */

type Emit = (p: AutoTailorProgress) => void

/** Run the AI tailor task to completion, returning the full response text. */
function tailorToCompletion(params: {
  resumeLatex: string
  jobDescription: string
  apiKey: string
  model: string
}): Promise<string> {
  return new Promise((resolve, reject) => {
    let buffer = ''
    let failed: string | null = null
    void runTailor(
      `auto_${Date.now().toString(36)}`,
      {
        task: 'tailor',
        resumeLatex: params.resumeLatex,
        jobDescription: params.jobDescription,
        history: [],
        userMessage:
          'Tailor this resume to the job description. Return the complete updated LaTeX document.',
        apiKey: params.apiKey,
        model: params.model
      },
      (chunk) => {
        if (chunk.delta) buffer += chunk.delta
        if (chunk.error) failed = chunk.error
        if (chunk.done) {
          if (failed) reject(new Error(failed))
          else resolve(buffer)
        }
      }
    )
  })
}

function uid(prefix: string): string {
  return `${prefix}_${Date.now().toString(36)}_${Math.random()
    .toString(36)
    .slice(2, 8)}`
}

/** Short, filesystem-friendly label for the version snapshot. */
function versionLabel(company: string, title: string): string {
  const parts = [company, title].filter(Boolean).join(' — ')
  return `Tailored: ${parts || 'captured job'}`.slice(0, 70)
}

export async function runAutoTailor(
  job: CapturedJob & { resumeId?: string },
  emit: Emit
): Promise<void> {
  const jobId = job.id
  try {
    emit({ jobId, stage: 'starting', message: 'Preparing…' })

    const settings = await store.getSettings()
    if (!settings.anthropicApiKey) {
      emit({
        jobId,
        stage: 'error',
        message: 'No API key',
        error: 'Add your Anthropic API key in Settings to use auto-tailor.'
      })
      return
    }

    const resumes = await store.listResumes()
    const doc = job.resumeId
      ? resumes.find((r) => r.id === job.resumeId) ?? null
      : resumes[0] ?? null
    if (!doc) {
      emit({
        jobId,
        stage: 'error',
        message: 'No resume',
        error: 'Create a resume before using auto-tailor.'
      })
      return
    }

    if (!job.markdown.trim()) {
      emit({
        jobId,
        stage: 'error',
        message: 'No job description',
        error: 'The captured page had no readable job description.'
      })
      return
    }

    emit({
      jobId,
      stage: 'tailoring',
      message: `Tailoring “${doc.name}” for ${job.company || job.title || 'this role'}…`
    })

    const response = await tailorToCompletion({
      resumeLatex: doc.content,
      jobDescription: job.markdown,
      apiKey: settings.anthropicApiKey,
      model: settings.model
    })

    const tailored = extractLatex(response)
    if (!tailored || !tailored.includes('\\begin{document}')) {
      emit({
        jobId,
        stage: 'error',
        message: 'No usable draft',
        error:
          'The assistant did not return a complete LaTeX document. Open the app and try the Tailor skill manually.'
      })
      return
    }

    emit({ jobId, stage: 'saving', message: 'Saving version and application…' })

    // Score before/after so the user can see whether it actually helped.
    const scoreBefore = analyzeAts(doc.content, job.markdown).score
    const scoreAfter = analyzeAts(tailored, job.markdown).score

    const version: ResumeVersion = {
      id: uid('ver'),
      resumeId: doc.id,
      content: tailored,
      label: versionLabel(job.company, job.title),
      createdAt: Date.now()
    }
    await store.saveVersion(version)

    const now = Date.now()
    const application: JobApplication = {
      id: uid('app'),
      company: job.company,
      title: job.title,
      jobUrl: job.url,
      location: job.location,
      status: 'saved',
      resumeId: doc.id,
      versionId: version.id,
      notes: job.markdown.slice(0, 1000),
      compensation: '',
      tags: ['auto-tailored'],
      createdAt: now,
      updatedAt: now
    }
    await store.saveApplication(application)

    emit({
      jobId,
      stage: 'done',
      message: `Tailored for ${job.company || job.title || 'the role'} — ATS ${scoreBefore} → ${scoreAfter}`,
      result: {
        applicationId: application.id,
        resumeId: doc.id,
        versionId: version.id,
        company: job.company,
        title: job.title,
        scoreBefore,
        scoreAfter
      }
    })
  } catch (err) {
    emit({
      jobId,
      stage: 'error',
      message: 'Auto-tailor failed',
      error: err instanceof Error ? err.message : String(err)
    })
  }
}
