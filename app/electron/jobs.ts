import type {
  JobListing,
  JobSource,
  JobSyncResult
} from '../shared/types.js'

/**
 * Syncs open job/internship listings from community-maintained GitHub repos.
 * Most of these (SimplifyJobs, vanshb03, cvrve, speedyapply) publish a
 * machine-readable `.github/scripts/listings.json`. We fetch the raw file and
 * normalize the various field spellings into our JobListing shape.
 */

function rawUrlFor(source: JobSource): string {
  if (source.kind === 'json-url' && source.url) return source.url
  const repo = source.repo ?? ''
  const branch = source.branch ?? 'main'
  const path = source.path ?? '.github/scripts/listings.json'
  return `https://raw.githubusercontent.com/${repo}/${branch}/${path}`
}

function pick<T = unknown>(obj: Record<string, unknown>, keys: string[]): T | undefined {
  for (const k of keys) {
    if (obj[k] !== undefined && obj[k] !== null) return obj[k] as T
  }
  return undefined
}

function normalizeLocation(raw: unknown): string {
  if (Array.isArray(raw)) return raw.filter(Boolean).join(' • ')
  if (typeof raw === 'string') return raw
  return ''
}

function normalizeListing(
  source: JobSource,
  item: Record<string, unknown>,
  index: number
): JobListing | null {
  const company = pick<string>(item, [
    'company_name',
    'company',
    'companyName',
    'employer'
  ])
  const title = pick<string>(item, ['title', 'role', 'position', 'job_title'])
  if (!company && !title) return null

  const url =
    pick<string>(item, ['url', 'apply_url', 'link', 'application_link']) ?? ''
  const active = pick<boolean>(item, ['active', 'is_active'])
  const visible = pick<boolean>(item, ['is_visible', 'visible'])
  const location = normalizeLocation(
    pick(item, ['locations', 'location', 'locations_str'])
  )
  const category =
    pick<string>(item, ['category', 'season', 'type', 'role_type']) ?? ''
  const sponsorship = pick<string>(item, ['sponsorship']) ?? ''
  const datePosted = pick<number>(item, [
    'date_posted',
    'date_updated',
    'posted',
    'created_at'
  ])
  const id =
    pick<string>(item, ['id', 'uuid']) ?? `${source.id}-${index}`

  return {
    id: `${source.id}:${id}`,
    sourceId: source.id,
    sourceName: source.name,
    company: (company ?? 'Unknown').toString().trim(),
    title: (title ?? '').toString().trim(),
    location,
    url,
    category,
    active: active !== false && visible !== false,
    sponsorship,
    datePosted: typeof datePosted === 'number' ? datePosted : undefined
  }
}

async function fetchSource(source: JobSource): Promise<JobListing[]> {
  const url = rawUrlFor(source)
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 20000)
  try {
    const res = await fetch(url, {
      signal: controller.signal,
      headers: { Accept: 'application/json, text/plain, */*' }
    })
    if (!res.ok) {
      throw new Error(`HTTP ${res.status} for ${url}`)
    }
    const data = (await res.json()) as unknown
    const arr = Array.isArray(data)
      ? data
      : Array.isArray((data as { listings?: unknown[] })?.listings)
        ? (data as { listings: unknown[] }).listings
        : []
    const listings: JobListing[] = []
    arr.forEach((item, i) => {
      if (item && typeof item === 'object') {
        const norm = normalizeListing(source, item as Record<string, unknown>, i)
        if (norm) listings.push(norm)
      }
    })
    return listings
  } finally {
    clearTimeout(timeout)
  }
}

export async function syncJobListings(
  sources: JobSource[]
): Promise<JobSyncResult> {
  const enabled = sources.filter((s) => s.enabled)
  const errors: { source: string; message: string }[] = []
  const all: JobListing[] = []

  const results = await Promise.allSettled(enabled.map((s) => fetchSource(s)))
  results.forEach((r, i) => {
    if (r.status === 'fulfilled') {
      all.push(...r.value)
    } else {
      errors.push({
        source: enabled[i].name,
        message: r.reason?.message ?? String(r.reason)
      })
    }
  })

  // De-dupe across sources by company+title+url.
  const seen = new Set<string>()
  const deduped = all.filter((l) => {
    const key = `${l.company.toLowerCase()}|${l.title.toLowerCase()}|${l.url}`
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })

  // Sort: active first, then most recently posted.
  deduped.sort((a, b) => {
    if (a.active !== b.active) return a.active ? -1 : 1
    return (b.datePosted ?? 0) - (a.datePosted ?? 0)
  })

  return {
    listings: deduped,
    fetchedAt: Date.now(),
    errors
  }
}
