// Parse a LaTeX resume into structured, plain-text fields that are easy to
// copy into external job-application forms (Workday, Greenhouse, Lever, …).
// Best-effort and tolerant: it understands the built-in template structure
// (\role{}{}{}{}, \section{}, itemize) but degrades gracefully for arbitrary
// resumes.

export interface ExperienceEntry {
  title: string
  dates: string
  company: string
  location: string
  bullets: string[]
}

export interface ResumeSection {
  heading: string
  /** Raw plain-text lines (for skills / summary / misc). */
  lines: string[]
  /** Structured entries when the section contains \role blocks. */
  entries: ExperienceEntry[]
}

export interface ParsedResume {
  name: string
  email: string
  phone: string
  location: string
  links: { label: string; url: string }[]
  sections: ResumeSection[]
  /** Whole resume as clean plain text. */
  plainText: string
}

/** Turn an inline LaTeX fragment into clean plain text. */
export function stripInline(input: string): string {
  let s = input
  // Drop line comments.
  s = s.replace(/(^|[^\\])%.*$/gm, '$1')
  // \href{url}{label} -> label
  s = s.replace(/\\href\{[^}]*\}\{([^}]*)\}/g, '$1')
  // \textbf{x}, \textit{x}, \emph{x}, \underline{x}, \texttt{x} -> x
  s = s.replace(/\\(?:textbf|textit|emph|underline|texttt|textsc|text)\{([^{}]*)\}/g, '$1')
  // \Huge \bfseries \small etc. size/shape commands -> remove
  s = s.replace(/\\(?:Huge|huge|Large|large|small|footnotesize|normalsize|bfseries|scshape|itshape)\b/g, '')
  // Escaped specials
  s = s.replace(/\\&/g, '&').replace(/\\%/g, '%').replace(/\\\$/g, '$').replace(/\\#/g, '#').replace(/\\_/g, '_')
  s = s.replace(/~/g, ' ')
  // LaTeX dash ligatures -> real characters (form fields show them literally).
  s = s.replace(/---/g, '\u2014').replace(/--/g, '\u2013')
  // Common math dots / bullets used as separators
  s = s.replace(/\$?\\(?:cdot|bullet|textbullet|textperiodcentered)\$?/g, '·')
  s = s.replace(/\$\\cdot\$/g, '·')
  // Line breaks
  s = s.replace(/\\\\(\[[^\]]*\])?/g, ' ')
  // Remaining commands
  s = s.replace(/\\[a-zA-Z@]+\*?/g, ' ')
  // Braces & leftover tex glyphs
  s = s.replace(/[{}$^]/g, ' ')
  return s.replace(/[ \t]+/g, ' ').replace(/\s*·\s*/g, ' · ').trim()
}

function extractBody(src: string): string {
  const m = src.match(/\\begin\{document\}([\s\S]*?)\\end\{document\}/)
  return m ? m[1] : src
}

function parseHeader(body: string): {
  name: string
  email: string
  phone: string
  location: string
  links: { label: string; url: string }[]
} {
  // Name: {\Huge\bfseries NAME} or {\Large\bfseries NAME} or first \textbf in center
  let name = ''
  const nameMatch =
    body.match(/\{\\(?:Huge|huge|Large|LARGE)\\?(?:bfseries)?\s*([^{}\\]+)\}/) ||
    body.match(/\\(?:name|textbf)\{([^{}]+)\}/)
  if (nameMatch) name = stripInline(nameMatch[1])

  const email =
    body.match(/\\href\{mailto:([^}]+)\}/)?.[1] ||
    body.match(/[\w.+-]+@[\w-]+\.[\w.-]+/)?.[0] ||
    ''

  const phone =
    body.match(/\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}/)?.[0] || ''

  const links: { label: string; url: string }[] = []
  const linkRe = /\\href\{(https?:\/\/[^}]+)\}\{([^}]*)\}/g
  let lm: RegExpExecArray | null
  while ((lm = linkRe.exec(body)) !== null) {
    links.push({ url: lm[1], label: stripInline(lm[2]) || lm[1] })
  }

  // Location: a "City, ST" pattern in the header area (before first \section)
  const headerArea = body.split(/\\section/)[0]
  const locMatch = headerArea.match(/([A-Z][a-zA-Z.]+(?: [A-Z][a-zA-Z.]+)*,\s*[A-Z]{2})\b/)
  const location = locMatch ? locMatch[1] : ''

  return { name, email, phone, location, links }
}

/** Does this string look like a date or date range? */
function isDateish(s: string): boolean {
  return (
    /\b(19|20)\d{2}\b/.test(s) ||
    /\bpresent\b|\bcurrent\b|\bnow\b/i.test(s) ||
    /\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b/i.test(s)
  )
}

/**
 * Read the next `count` brace-groups starting at `from`, respecting nesting and
 * skipping whitespace/newlines between them. Returns null if fewer are found.
 */
function readGroups(
  src: string,
  from: number,
  count: number
): { args: string[]; end: number } | null {
  const args: string[] = []
  let i = from
  for (let g = 0; g < count; g++) {
    while (i < src.length && /\s/.test(src[i])) i++
    if (src[i] !== '{') return null
    let depth = 1
    i++
    const start = i
    while (i < src.length && depth > 0) {
      if (src[i] === '{' && src[i - 1] !== '\\') depth++
      else if (src[i] === '}' && src[i - 1] !== '\\') depth--
      i++
    }
    args.push(src.slice(start, i - 1))
  }
  return { args, end: i }
}

/**
 * Normalize a 4-argument subheading into {title, dates, company, location}.
 *
 * Templates disagree on slot order, and the same macro is reused for education
 * with a different order:
 *   \role{Title}{Dates}{Company}{Location}                    (built-in)
 *   \resumeSubheading{Title}{Dates}{Company}{Location}        (experience)
 *   \resumeSubheading{School}{Location}{Degree}{Dates}        (education)
 * so decide from which slot actually holds a date.
 */
function normalizeSubheading(a: string, b: string, c: string, d: string) {
  const bDate = isDateish(b)
  const dDate = isDateish(d)
  if (dDate && !bDate) {
    // Education-style: org, location, title/degree, dates.
    return { title: c, dates: d, company: a, location: b }
  }
  // Experience-style (default): title, dates, org, location.
  return { title: a, dates: b, company: c, location: d }
}

function parseEntries(sectionBody: string): ExperienceEntry[] {
  type Hit = { start: number; end: number; entry: Omit<ExperienceEntry, 'bullets'> }
  const hits: Hit[] = []

  // 4-argument subheadings (experience / education).
  const headRe = /\\(?:role|resumeSubheading)\s*/g
  let hm: RegExpExecArray | null
  while ((hm = headRe.exec(sectionBody)) !== null) {
    const got = readGroups(sectionBody, hm.index + hm[0].length, 4)
    if (!got) continue
    const [a, b, c, d] = got.args.map((x) => stripInline(x))
    hits.push({
      start: hm.index,
      end: got.end,
      entry: normalizeSubheading(a, b, c, d)
    })
  }

  // 2-argument project headings: {Name | tech | link}{Dates}
  const projRe = /\\resumeProjectHeading\s*/g
  let pm: RegExpExecArray | null
  while ((pm = projRe.exec(sectionBody)) !== null) {
    const got = readGroups(sectionBody, pm.index + pm[0].length, 2)
    if (!got) continue
    const head = stripInline(got.args[0])
    // "Name | Stack | link" — the first segment is the project name.
    const [name, ...rest] = head.split(/\s*[|·]\s*/)
    hits.push({
      start: pm.index,
      end: got.end,
      entry: {
        title: name.trim(),
        dates: stripInline(got.args[1]),
        company: rest.join(' · ').trim(),
        location: ''
      }
    })
  }

  hits.sort((x, y) => x.start - y.start)

  return hits.map((h, i) => {
    const stop = i + 1 < hits.length ? hits[i + 1].start : sectionBody.length
    return { ...h.entry, bullets: parseBullets(sectionBody.slice(h.end, stop)) }
  })
}

function parseBullets(segment: string): string[] {
  const bullets: string[] = []

  // Template macro form: \resumeItem{...} — brace-matched so nested braces
  // (\textbf{}, \href{}{}) don't truncate the bullet.
  const macroRe = /\\resumeItem\s*/g
  let mm: RegExpExecArray | null
  while ((mm = macroRe.exec(segment)) !== null) {
    const got = readGroups(segment, mm.index + mm[0].length, 1)
    if (!got) continue
    const text = stripInline(got.args[0])
    if (text) bullets.push(text)
  }
  if (bullets.length) return bullets

  // Plain \item form.
  const itemRe =
    /\\item\s+([\s\S]*?)(?=\\item|\\end\{itemize\}|\\role|\\resumeSubheading|$)/g
  let im: RegExpExecArray | null
  while ((im = itemRe.exec(segment)) !== null) {
    const text = stripInline(im[1])
    if (text) bullets.push(text)
  }
  return bullets
}

export function parseResume(src: string): ParsedResume {
  const body = extractBody(src)
  const header = parseHeader(body)

  const sections: ResumeSection[] = []
  const sectionRe = /\\section\*?\{([^}]+)\}/g
  const heads: { heading: string; index: number; len: number }[] = []
  let sm: RegExpExecArray | null
  while ((sm = sectionRe.exec(body)) !== null) {
    heads.push({ heading: stripInline(sm[1]), index: sm.index, len: sm[0].length })
  }

  for (let i = 0; i < heads.length; i++) {
    const h = heads[i]
    const end = i + 1 < heads.length ? heads[i + 1].index : body.length
    const content = body.slice(h.index + h.len, end)
    const entries = parseEntries(content)
    // Non-entry text: drop the blocks already captured as entries, keep the
    // rest as lines. A section with no entries (Skills, Summary) keeps its
    // itemize content — that's where its text lives.
    let leftover = content.replace(/\\role\{[^}]*\}\{[^}]*\}\{[^}]*\}\{[^}]*\}/g, '')
    if (entries.length > 0) {
      leftover = leftover.replace(/\\begin\{itemize\}[\s\S]*?\\end\{itemize\}/g, '')
    } else {
      // Keep the text but split on LaTeX line breaks so each "Label: a, b, c"
      // row becomes its own copyable line.
      leftover = leftover
        .replace(/\\begin\{itemize\}(\[[^\]]*\])?/g, '')
        .replace(/\\end\{itemize\}/g, '')
    }
    const lines = leftover
      .split(/\\\\|\n/)
      .map((l) => stripInline(l))
      .filter((l) => l.length > 1)
    sections.push({ heading: h.heading, lines, entries })
  }

  const plainText = buildPlainText(header, sections)
  return { ...header, sections, plainText }
}

function buildPlainText(
  header: ReturnType<typeof parseHeader>,
  sections: ResumeSection[]
): string {
  const out: string[] = []
  if (header.name) out.push(header.name)
  const contact = [header.location, header.email, header.phone]
    .filter(Boolean)
    .join(' · ')
  if (contact) out.push(contact)
  if (header.links.length) out.push(header.links.map((l) => l.url).join(' · '))
  out.push('')
  for (const s of sections) {
    out.push(s.heading.toUpperCase())
    for (const l of s.lines) out.push(l)
    for (const e of s.entries) {
      const headline = [e.title, e.company].filter(Boolean).join(' — ')
      const right = [e.dates, e.location].filter(Boolean).join(' · ')
      out.push(right ? `${headline} (${right})` : headline)
      for (const b of e.bullets) out.push(`• ${b}`)
    }
    out.push('')
  }
  return out.join('\n').replace(/\n{3,}/g, '\n\n').trim()
}
