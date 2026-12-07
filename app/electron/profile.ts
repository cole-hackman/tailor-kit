import { parseResume } from '../shared/resumeParse.js'
import type { AutofillProfile } from './bridge.js'

/**
 * Turn a LaTeX resume into the flat field set an application form wants.
 * Everything here is derived from the resume text — nothing is invented.
 */

/** "Jan 2023 -- Present" → { start: "Jan 2023", end: "Present" } */
function splitDates(dates: string): { start: string; end: string } {
  const parts = dates.split(/\s*(?:--|—|–|-|to)\s*/i).filter(Boolean)
  if (parts.length >= 2) {
    return { start: parts[0].trim(), end: parts[parts.length - 1].trim() }
  }
  return { start: dates.trim(), end: '' }
}

/** "San Francisco, CA" → { city, state } */
function splitLocation(loc: string): { city: string; state: string } {
  const m = loc.match(/^(.*?),\s*([A-Za-z.]{2,20})$/)
  if (m) return { city: m[1].trim(), state: m[2].trim() }
  return { city: loc.trim(), state: '' }
}

function splitName(full: string): { first: string; last: string } {
  const parts = full.trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return { first: '', last: '' }
  if (parts.length === 1) return { first: parts[0], last: '' }
  return { first: parts[0], last: parts.slice(1).join(' ') }
}

function findLink(
  links: { label: string; url: string }[],
  host: string
): string {
  return links.find((l) => l.url.toLowerCase().includes(host))?.url ?? ''
}

const EXPERIENCE_HEADINGS = /experience|employment|work/i
const EDUCATION_HEADINGS = /education|academic/i
const SKILL_HEADINGS = /skill|technolog|technical/i

export function buildProfile(
  latex: string,
  resumeName: string
): AutofillProfile {
  const p = parseResume(latex)
  const { first, last } = splitName(p.name)

  const expSections = p.sections.filter((s) => EXPERIENCE_HEADINGS.test(s.heading))
  const eduSection = p.sections.find((s) => EDUCATION_HEADINGS.test(s.heading))
  const skillSections = p.sections.filter((s) => SKILL_HEADINGS.test(s.heading))

  // Many resumes omit a personal location in the header; fall back to the
  // school's location, which is where a student usually is.
  const eduLocation = eduSection?.entries[0]?.location ?? ''
  const effectiveLocation = p.location || eduLocation
  const { city, state } = splitLocation(effectiveLocation)

  const experience = expSections
    .flatMap((s) => s.entries)
    .map((e) => {
      const { start, end } = splitDates(e.dates)
      return {
        title: e.title,
        company: e.company,
        location: e.location,
        dates: e.dates,
        startDate: start,
        endDate: end,
        // Forms usually want one text blob for "description".
        description: e.bullets.map((b) => `• ${b}`).join('\n')
      }
    })

  // The parser normalizes education to {title: degree, company: school}.
  const edu = eduSection?.entries[0]
  const school = edu?.company ?? ''
  const degree = edu?.title ?? ''
  const gradDate = edu ? splitDates(edu.dates).end : ''

  const skills = skillSections
    .flatMap((s) => s.lines)
    .join('; ')
    .slice(0, 2000)

  return {
    firstName: first,
    lastName: last,
    fullName: p.name,
    email: p.email,
    phone: p.phone,
    location: effectiveLocation,
    city,
    state,
    linkedin: findLink(p.links, 'linkedin.com'),
    github: findLink(p.links, 'github.com'),
    website:
      p.links.find(
        (l) =>
          !/linkedin\.com|github\.com|mailto:/i.test(l.url)
      )?.url ?? '',
    school,
    degree,
    gradDate,
    currentCompany: experience[0]?.company ?? '',
    currentTitle: experience[0]?.title ?? '',
    experience: experience.slice(0, 6),
    skills,
    resumeName
  }
}
