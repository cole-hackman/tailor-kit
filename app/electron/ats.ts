import type {
  AtsReport,
  BulletFinding,
  FormatCheck,
  KeywordHit,
  NearMiss
} from '../shared/types.js'

/**
 * A local, dependency-free ATS/keyword analyzer. It strips LaTeX markup from
 * the resume, extracts salient terms from the job description, and reports
 * coverage. No network calls — this runs instantly and privately.
 */

const STOPWORDS = new Set([
  'the','and','for','with','you','your','our','are','was','were','will','have',
  'has','had','this','that','these','those','from','into','onto','over','under',
  'about','above','below','between','through','during','before','after','a','an',
  'to','of','in','on','at','by','as','is','be','or','it','its','we','they','their',
  'not','but','can','all','any','who','whom','which','what','when','where','why',
  'how','than','then','them','there','here','also','may','must','should','would',
  'could','get','got','per','via','etc','using','use','used','work','working',
  'role','team','teams','company','job','position','candidate','candidates',
  'experience','years','year','plus','strong','excellent','ability','including',
  'include','includes','across','within','around','more','most','well','good',
  'great','looking','join','help','build','building','make','making','new','high',
  'like','need','needs','required','requirement','requirements','responsibilities',
  'responsibility','preferred','nice','bonus','ideal','ideally','skills','skill',
  'knowledge','understanding','familiar','familiarity','proven','track','record'
])

// Curated skill dictionaries let us classify hits and catch multi-word terms.
const HARD_SKILLS = [
  'javascript','typescript','python','java','c++','c#','go','golang','rust','ruby',
  'php','scala','kotlin','swift','objective-c','r','matlab','sql','nosql','html',
  'css','react','react native','angular','vue','svelte','next.js','node.js','node',
  'express','django','flask','fastapi','spring','spring boot','rails','.net','laravel',
  'graphql','rest','grpc','postgresql','postgres','mysql','mongodb','redis','dynamodb',
  'cassandra','elasticsearch','kafka','rabbitmq','aws','azure','gcp','google cloud',
  'kubernetes','docker','terraform','ansible','jenkins','circleci','github actions',
  'ci/cd','microservices','serverless','lambda','ec2','s3','machine learning','ml',
  'deep learning','pytorch','tensorflow','keras','scikit-learn','pandas','numpy',
  'spark','hadoop','airflow','tableau','power bi','looker','snowflake','dbt',
  'linux','bash','git','agile','scrum','kanban','jira','figma','sketch','jest',
  'cypress','playwright','selenium','webpack','vite','redux','tailwind','sass',
  'a/b testing','sql','etl','data pipeline','api','oauth','jwt','saml',
  'product roadmap','roadmap','user research','wireframe','prototyping','analytics',
  'sql','excel','salesforce','hubspot','amplitude','mixpanel','google analytics',
  'go-to-market','gtm','okrs','kpis','stakeholder','pricing','market research'
]

const SOFT_SKILLS = [
  'communication','leadership','collaboration','ownership','mentorship','mentoring',
  'problem solving','problem-solving','analytical','strategic','cross-functional',
  'stakeholder management','prioritization','execution','autonomy','adaptability',
  'creativity','empathy','negotiation','presentation','storytelling'
]

export function stripLatex(src: string): string {
  let s = src
  // Drop comments.
  s = s.replace(/(^|[^\\])%.*$/gm, '$1')
  // Remove common command wrappers but keep their text argument.
  s = s.replace(/\\(textbf|textit|emph|underline|texttt|section|subsection|item|href|url|href)\s*\{([^{}]*)\}/g, ' $2 ')
  // Remove remaining backslash commands.
  s = s.replace(/\\[a-zA-Z@]+\*?/g, ' ')
  // Strip braces and common tex glyphs.
  s = s.replace(/[{}$&#~^_\\]/g, ' ')
  return s.replace(/\s+/g, ' ').trim()
}

function tokenize(text: string): string[] {
  return (text.toLowerCase().match(/[a-z0-9][a-z0-9+.#/-]*[a-z0-9+#]|[a-z0-9]/g) ?? [])
}

function countPhrase(haystack: string, phrase: string): boolean {
  // Word-boundary-ish match that tolerates the special chars in tech terms.
  const escaped = phrase.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const re = new RegExp(`(^|[^a-z0-9])${escaped}([^a-z0-9]|$)`, 'i')
  return re.test(haystack)
}

interface FreqEntry {
  term: string
  weight: number
}

function extractJdKeywords(jd: string): FreqEntry[] {
  const lower = ' ' + jd.toLowerCase() + ' '
  const scores = new Map<string, number>()

  // 1) Dictionary hits (multi-word aware), weighted higher.
  for (const skill of [...HARD_SKILLS, ...SOFT_SKILLS]) {
    if (countPhrase(lower, skill)) {
      scores.set(skill, (scores.get(skill) ?? 0) + 3)
    }
  }

  // 2) Salient single tokens by frequency.
  const tokens = tokenize(jd)
  const freq = new Map<string, number>()
  for (const t of tokens) {
    if (t.length < 3) continue
    if (STOPWORDS.has(t)) continue
    if (/^\d+$/.test(t)) continue
    freq.set(t, (freq.get(t) ?? 0) + 1)
  }
  for (const [t, c] of freq) {
    if (c >= 2 && !scores.has(t)) scores.set(t, c)
  }

  return [...scores.entries()]
    .map(([term, weight]) => ({ term, weight }))
    .sort((a, b) => b.weight - a.weight)
    .slice(0, 40)
}

// ---- Structural ATS checks (LaTeX-aware, no job description needed) --------

/** Section headers ATS parsers reliably recognize. */
const STANDARD_SECTIONS = [
  'experience', 'work experience', 'professional experience', 'employment',
  'education', 'skills', 'technical skills', 'projects', 'summary',
  'professional summary', 'objective', 'certifications', 'publications',
  'awards', 'leadership', 'activities', 'research', 'coursework'
]

function extractSectionNames(src: string): string[] {
  const names: string[] = []
  const re = /\\section\*?\{([^}]*)\}/g
  let m: RegExpExecArray | null
  while ((m = re.exec(src)) !== null) {
    const clean = stripLatex(m[1]).trim()
    if (clean) names.push(clean)
  }
  return names
}

export function checkFormat(src: string): FormatCheck[] {
  const checks: FormatCheck[] = []
  const body = src.replace(/(^|[^\\])%.*$/gm, '$1')

  // 1) Multi-column layout used for the page body.
  const hasMulticol = /\\begin\{multicols\}|\\usepackage\{multicol\}|\\twocolumn/.test(body)
  checks.push({
    id: 'columns',
    label: 'Single-column layout',
    status: hasMulticol ? 'fail' : 'pass',
    detail: hasMulticol
      ? 'Multi-column layout detected — ATS parsers commonly read across columns and scramble the text.'
      : 'Single column. ATS parsers read this in the correct order.'
  })

  // 2) Graphics carrying information.
  const hasGraphics = /\\includegraphics|\\begin\{tikzpicture\}|\\pgfplots/.test(body)
  checks.push({
    id: 'graphics',
    label: 'No graphics or charts',
    status: hasGraphics ? 'fail' : 'pass',
    detail: hasGraphics
      ? 'Images/charts detected — ATS cannot read text inside graphics.'
      : 'No images or charts. All content is machine-readable text.'
  })

  // 3) Contact info inside a header/footer.
  const headerContact =
    /\\(fancyhead|fancyfoot|lhead|rhead|chead|lfoot|rfoot|cfoot)\s*(\[[^\]]*\])?\{[^}]*(@|\d{3}[-.\s]?\d{4})/.test(body)
  checks.push({
    id: 'header-contact',
    label: 'Contact details in the body',
    status: headerContact ? 'fail' : 'pass',
    detail: headerContact
      ? 'Contact info appears in a page header/footer — many ATS drop header content entirely.'
      : 'Contact details are in the document body where ATS will read them.'
  })

  // 4) Section headers ATS recognizes.
  const sections = extractSectionNames(body)
  const nonStandard = sections.filter(
    (s) => !STANDARD_SECTIONS.some((std) => s.toLowerCase().includes(std))
  )
  checks.push({
    id: 'sections',
    label: 'Standard section headers',
    status: nonStandard.length ? 'warn' : 'pass',
    detail: nonStandard.length
      ? `Non-standard headers: ${nonStandard.join(', ')}. ATS maps standard names (Experience, Education, Skills, Projects) more reliably.`
      : sections.length
        ? `All ${sections.length} section headers are standard.`
        : 'No \\section commands found — make sure sections are clearly labelled.'
  })

  // 5) Tabular used for page layout vs. date alignment.
  const tabularCount = (body.match(/\\begin\{tabular\*?\}/g) ?? []).length
  const layoutTabular = /\\begin\{tabular\}\{[^}]*p\{[^}]*\}[^}]*p\{/.test(body)
  checks.push({
    id: 'tables',
    label: 'No tables holding content',
    status: layoutTabular ? 'warn' : 'pass',
    detail: layoutTabular
      ? 'A multi-column tabular appears to hold body content — move it to plain paragraphs/itemize.'
      : tabularCount > 0
        ? `${tabularCount} tabular block(s), consistent with right-aligned dates — this pattern parses fine.`
        : 'No tables.'
  })

  // 6) Consistent date formatting.
  const text = stripLatex(body)
  const dashRanges = (text.match(/\b\d{4}\s*[–—-]{1,2}\s*(\d{4}|Present)/gi) ?? []).length
  const slashDates = (text.match(/\b\d{1,2}\/\d{4}\b/g) ?? []).length
  const mixedDates = dashRanges > 0 && slashDates > 0
  checks.push({
    id: 'dates',
    label: 'Consistent date format',
    status: mixedDates ? 'warn' : 'pass',
    detail: mixedDates
      ? 'Mixed date formats (e.g. "2024 – 2025" and "06/2025"). Pick one and apply it everywhere.'
      : 'Date formatting is consistent.'
  })

  // 7) Length.
  const words = text.split(/\s+/).filter(Boolean).length
  checks.push({
    id: 'length',
    label: 'Appropriate length',
    status: words > 900 ? 'warn' : 'pass',
    detail:
      words > 900
        ? `~${words} words — likely over one page. Aim for 400–700 for early-career roles.`
        : `~${words} words, consistent with a one-page resume.`
  })

  return checks
}

function formatScoreFrom(checks: FormatCheck[]): number {
  if (!checks.length) return 0
  const points = checks.reduce(
    (sum, c) => sum + (c.status === 'pass' ? 1 : c.status === 'warn' ? 0.5 : 0),
    0
  )
  return Math.round((points / checks.length) * 100)
}

// ---- Bullet quality --------------------------------------------------------

const WEAK_OPENERS = [
  'responsible for', 'helped with', 'helped to', 'worked on', 'assisted with',
  'assisted in', 'duties included', 'tasked with', 'participated in',
  'involved in', 'in charge of', 'contributed to'
]

/** Pull the text of each \item / \resumeItem bullet out of the LaTeX. */
export function extractBullets(src: string): string[] {
  const bullets: string[] = []
  const body = src.replace(/(^|[^\\])%.*$/gm, '$1')

  // Template-defined bullet macros, e.g. \resumeItem{...} — brace-matched.
  const macroRe = /\\resumeItem\s*\{/g
  let mm: RegExpExecArray | null
  while ((mm = macroRe.exec(body)) !== null) {
    let depth = 1
    let i = mm.index + mm[0].length
    const start = i
    while (i < body.length && depth > 0) {
      if (body[i] === '{' && body[i - 1] !== '\\') depth++
      else if (body[i] === '}' && body[i - 1] !== '\\') depth--
      i++
    }
    const text = stripLatex(body.slice(start, i - 1)).trim()
    if (text.length > 15) bullets.push(text)
  }

  // Plain \item bullets.
  const itemRe = /\\item\s+([\s\S]*?)(?=\\item|\\end\{itemize\}|\\resumeItem|$)/g
  let im: RegExpExecArray | null
  while ((im = itemRe.exec(body)) !== null) {
    const text = stripLatex(im[1]).trim()
    if (text.length > 15 && !bullets.includes(text)) bullets.push(text)
  }

  return bullets
}

export function analyzeBullets(src: string): BulletFinding[] {
  const findings: BulletFinding[] = []
  for (const text of extractBullets(src)) {
    const lower = text.toLowerCase()
    const issues: BulletFinding['issues'] = []

    const weak = WEAK_OPENERS.find((w) => lower.startsWith(w) || lower.includes(w))
    if (weak) issues.push('weak-opener')

    // Any digit, percentage, or magnitude word counts as quantification.
    if (!/\d|\b(?:doubled|tripled|halved|hundreds|thousands|millions)\b/i.test(text)) {
      issues.push('no-metric')
    }
    if (text.split(/\s+/).length > 45) issues.push('too-long')

    if (issues.length) {
      const parts: string[] = []
      if (issues.includes('weak-opener')) {
        parts.push(
          `replace the passive opener${weak ? ` ("${weak}")` : ''} with a strong verb (Built, Led, Designed, Reduced)`
        )
      }
      if (issues.includes('no-metric')) {
        parts.push('add a number — scale, time saved, quality delta, or money')
      }
      if (issues.includes('too-long')) {
        parts.push('trim to under ~2 lines so it stays scannable')
      }
      findings.push({ text, issues, suggestion: parts.join('; ') })
    }
  }
  return findings
}

// ---- Near-miss detection ---------------------------------------------------

/** Terms sharing a stem, where the resume uses a different form than the JD. */
function findNearMisses(resumeText: string, jobKeywords: KeywordHit[]): NearMiss[] {
  const misses: NearMiss[] = []
  const resumeWords = new Set(tokenize(resumeText))
  for (const k of jobKeywords) {
    if (k.inResume) continue
    const head = k.keyword.split(/[\s/]+/)[0]
    if (head.length < 5) continue
    const stem = head.slice(0, Math.max(4, head.length - 3))
    for (const w of resumeWords) {
      if (w !== head && w.startsWith(stem) && Math.abs(w.length - head.length) <= 4) {
        misses.push({ jobTerm: k.keyword, resumeTerm: w })
        break
      }
    }
  }
  return misses.slice(0, 10)
}

function countOccurrences(haystack: string, phrase: string): number {
  const escaped = phrase.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const re = new RegExp(`(^|[^a-z0-9])${escaped}([^a-z0-9]|$)`, 'gi')
  return (haystack.match(re) ?? []).length
}

export function analyzeAts(resumeLatex: string, jobDescription: string): AtsReport {
  const resumeText = ' ' + stripLatex(resumeLatex).toLowerCase() + ' '
  const jdKeywords = extractJdKeywords(jobDescription)

  // Tier by how strongly the JD emphasizes the term (dictionary hits score 3+,
  // repeated tokens score by frequency).
  const jobKeywords: KeywordHit[] = jdKeywords.map((k) => {
    const count = countOccurrences(resumeText, k.term)
    return {
      keyword: k.term,
      inResume: count > 0,
      weight: k.weight,
      count,
      tier: k.weight >= 5 ? 'critical' : k.weight >= 3 ? 'important' : 'standard'
    }
  })

  const matched = jobKeywords.filter((k) => k.inResume)
  const missing = jobKeywords.filter((k) => !k.inResume)

  const totalWeight = jobKeywords.reduce((s, k) => s + k.weight, 0) || 1
  const matchedWeight = matched.reduce((s, k) => s + k.weight, 0)
  const score = Math.round((matchedWeight / totalWeight) * 100)

  const resumeWords = stripLatex(resumeLatex).split(/\s+/).filter(Boolean)

  const hardSkills = jobKeywords
    .filter((k) => HARD_SKILLS.includes(k.keyword))
    .map((k) => k.keyword)
  const softSkills = jobKeywords
    .filter((k) => SOFT_SKILLS.includes(k.keyword))
    .map((k) => k.keyword)

  const formatChecks = checkFormat(resumeLatex)
  const formatScore = formatScoreFrom(formatChecks)
  const bulletFindings = analyzeBullets(resumeLatex)
  const nearMisses = findNearMisses(resumeText, jobKeywords)

  const suggestions: string[] = []

  // Critical misses first — these are what actually sink an application.
  const missingCritical = missing.filter((m) => m.tier === 'critical')
  if (missingCritical.length) {
    suggestions.push(
      `Missing CRITICAL keywords the JD leans on: ${missingCritical
        .slice(0, 6)
        .map((m) => m.keyword)
        .join(', ')}. Add these first where truthful.`
    )
  }
  if (nearMisses.length) {
    suggestions.push(
      `Near-misses — cheapest wins, just match the JD's exact wording: ${nearMisses
        .slice(0, 4)
        .map((n) => `"${n.resumeTerm}" → "${n.jobTerm}"`)
        .join(', ')}.`
    )
  }
  const missingHard = missing.filter((m) => HARD_SKILLS.includes(m.keyword))
  if (missingHard.length) {
    suggestions.push(
      `Hard skills the JD emphasizes that you don't list: ${missingHard
        .slice(0, 6)
        .map((m) => m.keyword)
        .join(', ')}. If you have them, add them to Skills.`
    )
  }
  const noMetric = bulletFindings.filter((b) => b.issues.includes('no-metric')).length
  const weak = bulletFindings.filter((b) => b.issues.includes('weak-opener')).length
  if (weak) {
    suggestions.push(
      `${weak} bullet${weak > 1 ? 's' : ''} open passively ("Responsible for", "Helped with"). Lead with a strong verb instead.`
    )
  }
  if (noMetric) {
    suggestions.push(
      `${noMetric} bullet${noMetric > 1 ? 's' : ''} carry no number. Add scale, time saved, quality delta, or money where you have it.`
    )
  }
  for (const c of formatChecks) {
    if (c.status === 'fail') suggestions.push(`Formatting: ${c.detail}`)
  }
  if (score >= 80) {
    suggestions.push('Strong keyword coverage — focus on quantifying impact in your bullets.')
  } else if (score < 50) {
    suggestions.push(
      'Low keyword coverage — run the "Tailor to JD" or "ATS optimize" skill to align the resume with this posting.'
    )
  }

  return {
    score,
    matchedKeywords: matched.map((m) => m.keyword),
    missingKeywords: missing.map((m) => m.keyword),
    jobKeywords,
    suggestions,
    wordCount: resumeWords.length,
    hardSkills,
    softSkills,
    formatScore,
    formatChecks,
    bulletFindings,
    nearMisses
  }
}
