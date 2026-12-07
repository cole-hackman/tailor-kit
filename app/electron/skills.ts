import type { ResumeSkill } from '../shared/types.js'

/**
 * Resume skill library.
 *
 * The frameworks below are adapted from the MIT-licensed ResumeSkills
 * collection (https://github.com/Paramchoudhary/ResumeSkills, © 2026 Resume
 * Skills Contributors). Each skill there is a long-form SKILL.md written for a
 * general-purpose agent; here they are condensed into focused instruction
 * blocks that get appended to this app's system prompt for one request, so the
 * assistant applies a specific framework instead of generic advice.
 *
 * `producesResume` tells the UI whether to expect a LaTeX draft back (and show
 * an "Apply to editor" button) or plain advice.
 */

export const SKILLS: ResumeSkill[] = [
  // ---- Optimize ------------------------------------------------------------
  {
    id: 'tailor',
    name: 'Tailor to JD',
    description: 'Rewrite the resume for this specific job while staying truthful.',
    category: 'optimize',
    producesResume: true,
    needsJobDescription: true,
    framework: `Apply the RESUME TAILORING framework.

1. Mirror the job description's exact terminology wherever the candidate
   genuinely has the experience (ATS matches strings, not synonyms).
2. Reorder bullets and sections so the most relevant experience is highest.
   Relevance beats chronology within a role's bullet list.
3. Rewrite bullets to emphasize the overlap with this role's responsibilities;
   cut or compress bullets that don't serve this application.
4. Fold the JD's critical hard skills into the Skills section IF the candidate
   demonstrably has them elsewhere in the resume.
5. NEVER add an employer, title, date, degree, tool, or metric that isn't
   already supported. If a keyword can't be added truthfully, list it under
   "Gaps" instead of inserting it.

Return the complete updated LaTeX document, then a short changelog of what you
changed and why, then a "Gaps" list of JD keywords you could NOT add truthfully.`
  },
  {
    id: 'ats',
    name: 'ATS optimize',
    description: 'Maximize keyword match and fix ATS-hostile formatting.',
    category: 'optimize',
    producesResume: true,
    needsJobDescription: true,
    framework: `Apply the ATS OPTIMIZATION framework.

Extract three keyword classes from the JD: hard skills (languages, tools,
certifications, methodologies), soft skills, and industry/domain terms.

For each, check the resume for an EXACT string match, then near-misses
(e.g. resume says "risk mitigation", JD says "risk management" — flag as a
near-miss worth changing to the exact term).

Keyword placement priority:
  1. Professional summary — the 5-8 most important keywords, naturally.
  2. Skills section — exact phrasing from the JD.
  3. Experience bullets — woven into achievements, never stuffed.

Density: critical keywords 2-4 mentions across the resume; important keywords
1-2. Vary phrasing naturally; do not keyword-stuff.

Also verify ATS-safe structure: single column, no tables/text boxes/graphics for
content, standard section headers ("Experience", "Education", "Skills",
"Summary"), consistent date formats, contact details in the body rather than a
header/footer.

Report matched keywords (with counts), missing critical keywords, and
near-misses. Then return the complete updated LaTeX document with truthful
keyword improvements, and give an estimated new match score.`
  },
  {
    id: 'bullets',
    name: 'Sharpen bullets',
    description: 'Rewrite bullets into achievement statements with impact.',
    category: 'optimize',
    producesResume: true,
    needsJobDescription: false,
    framework: `Apply the BULLET WRITING framework.

Use the X-Y-Z formula (Google): "Accomplished [X] as measured by [Y] by doing [Z]".
Condensed STAR/CAR is also acceptable: challenge → action → measurable result.

Eliminate duty-listing and passive openers: "Responsible for", "Helped with",
"Worked on", "Assisted with", "Duties included", "Tasked with".

Open every bullet with a strong verb, chosen for what the bullet actually shows:
  Leadership: Led, Directed, Spearheaded, Orchestrated, Mentored
  Achievement: Achieved, Delivered, Exceeded, Secured
  Growth: Grew, Increased, Scaled, Accelerated
  Creation: Built, Designed, Launched, Pioneered, Established
  Optimization: Streamlined, Optimized, Automated, Reduced, Refactored
  Analysis: Analyzed, Diagnosed, Evaluated, Audited
  Problem-solving: Resolved, Debugged, Eliminated, Mitigated

Do not invent metrics. If a bullet lacks a number, either surface a real one the
candidate already stated elsewhere, or strengthen the verb and specificity and
flag it as "add a metric if you have one."

Return the complete updated LaTeX document plus a before/after list.`
  },
  {
    id: 'quantify',
    name: 'Add metrics',
    description: 'Find bullets missing numbers and surface quantification angles.',
    category: 'optimize',
    producesResume: true,
    needsJobDescription: false,
    framework: `Apply the QUANTIFICATION framework.

Scan every bullet for a measurable dimension. The four families:
  SCALE    — users, records, requests, team size, budget, transactions, LOC
  TIME     — duration cut, latency, cycle time, frequency, time saved
  QUALITY  — error/defect rate, coverage, uptime, satisfaction, accuracy
  MONEY    — revenue, cost saved, ARR, spend managed

For each unquantified bullet, ask the specific question that would produce the
number ("how many users?", "how much faster?", "how many tests?").

CRITICAL: never fabricate a figure. If the candidate hasn't supplied it, present
it as a question for them to answer, or as a clearly-marked placeholder such as
[X users]. Prefer real numbers already present elsewhere in their materials.

Return: (1) a table of unquantified bullets with the question to answer for each,
(2) the complete updated LaTeX document with any metrics you could legitimately
carry over, leaving explicit placeholders elsewhere.`
  },
  {
    id: 'format',
    name: 'Fix formatting',
    description: 'Enforce ATS-friendly, scannable LaTeX structure.',
    category: 'optimize',
    producesResume: true,
    needsJobDescription: false,
    framework: `Apply the ATS FORMATTING framework, adapted to LaTeX.

Check and fix:
  - Single-column layout. Flag multicol/tabular used for LAYOUT (two-column
    body). Note: tabular used only to right-align dates within one line is fine
    and widely used in resume templates — do not break it.
  - Standard section headers: Experience / Education / Skills / Projects /
    Summary. Rename creative headers.
  - No graphics, charts, skill bars, or icons carrying information.
  - Contact details in the document body, not in fancyhdr headers/footers.
  - Consistent date formats throughout (pick one and apply everywhere).
  - Standard bullets via itemize; consistent font sizes within a section.
  - Reliable one-page fit for early-career; flag overflow risk.

Preserve the candidate's template and packages — make minimal, surgical changes.
Return the complete updated LaTeX document plus a list of issues fixed and any
you deliberately left alone (with the reason).`
  },
  {
    id: 'sections',
    name: 'Build a section',
    description: 'Draft or restructure a summary/skills/experience section.',
    category: 'optimize',
    producesResume: true,
    needsJobDescription: false,
    framework: `Apply the SECTION BUILDING framework.

Summary (3-4 lines): role identity + years/level + 2-3 signature strengths +
the value offered. Load the highest-priority keywords here. Skip a summary
entirely for early-career resumes if space is tight — it's the first cut.

Skills: group by category (Languages / Frameworks / Infrastructure / Practices).
Use exact JD phrasing. List only what the candidate could discuss in an
interview. No proficiency bars or self-rated percentages.

Experience: reverse chronological; 2-4 bullets per role; most recent and most
relevant roles get the most bullets. Each bullet is an achievement, not a duty.

Projects: strongest for early-career. Name + stack + link + 1-2 impact bullets.

Education: for students/new grads place it near the top; include GPA if ≥3.5.

Return the complete updated LaTeX document.`
  },

  // ---- Strategy ------------------------------------------------------------
  {
    id: 'analyze_jd',
    name: 'Analyze JD',
    description: 'Match score, gap analysis, red flags, apply/skip call.',
    category: 'strategy',
    producesResume: false,
    needsJobDescription: true,
    framework: `Apply the JOB DESCRIPTION ANALYSIS framework. Do NOT modify the resume.

1. Split requirements into REQUIRED and PREFERRED.
2. Extract hard skills, soft skills, and domain/industry terms.
3. Score:
     required_pct  = candidate's required skills met / total required
     preferred_pct = candidate's preferred skills met / total preferred
     match = required_pct × 0.7 + preferred_pct × 0.3
   Interpretation:
     90-100 overqualified · 75-89 excellent, apply now · 60-74 good, apply with a
     strong cover letter · 50-59 stretch, apply if genuinely interested ·
     <50 under-qualified, skip unless it's a dream role.
4. Gap analysis — classify each miss as CRITICAL (deal-breaker), MAJOR
   (addressable, address it in the cover letter), or MINOR (downplay or map to
   an adjacent skill).
5. Red flags — note workload signals ("wear many hats", "fast-paced",
   "hit the ground running"), culture signals ("rockstar", "like a family"),
   and vague or missing compensation.
6. Close with a recommendation and the 3 things to emphasize if applying.`
  },
  {
    id: 'summarize_jd',
    name: 'Summarize JD',
    description: 'Condense the posting to must-haves and ATS keywords.',
    category: 'strategy',
    producesResume: false,
    needsJobDescription: true,
    framework: `Summarize the job description. Do NOT modify the resume.

Cover: the role in one sentence; must-have hard skills; nice-to-haves; the
seniority signal; and the top ~15 keywords an ATS will scan for, ordered by how
often/prominently the posting mentions them. Flag anything ambiguous about
scope, level, or location.`
  },
  {
    id: 'tech_resume',
    name: 'Tech role tune-up',
    description: 'Optimize specifically for SWE / PM / data roles.',
    category: 'specialized',
    producesResume: true,
    needsJobDescription: false,
    framework: `Apply the TECHNICAL RESUME framework.

Lead bullets with the engineering substance: what you built, the architecture
decision, the constraint you designed around — then the impact. Name the stack
inline where it's load-bearing rather than only in the Skills block.

Signals that carry weight for technical screens: scale (RPS, data volume, users),
performance deltas (latency, cost, build time), reliability (uptime, coverage,
incident reduction), ownership (designed, owned end-to-end, sole engineer), and
collaboration (code review, RFCs, mentoring, cross-team).

Keep Skills factual and grouped; drop anything you couldn't whiteboard.
For PM-leaning roles, shift emphasis to discovery, prioritization, metrics moved,
and cross-functional influence, while keeping technical credibility.

Return the complete updated LaTeX document.`
  },
  {
    id: 'career_change',
    name: 'Translate experience',
    description: 'Reframe existing experience for a different domain.',
    category: 'specialized',
    producesResume: true,
    needsJobDescription: true,
    framework: `Apply the CAREER TRANSLATION framework.

Map each existing responsibility to its equivalent in the target domain, and
restate it in the target domain's vocabulary without changing what happened.
Lead with genuinely transferable capabilities: analysis, stakeholder management,
systems thinking, ownership, communication, measurement.

De-emphasize domain-specific jargon from the old field that won't parse in the
new one. Where a gap is real, name it and pair it with the closest adjacent
evidence rather than hiding it.

Return the complete updated LaTeX document plus a translation table
(old framing → new framing) and the gaps to address in a cover letter.`
  },

  // ---- Documents -----------------------------------------------------------
  {
    id: 'cover_letter',
    name: 'Cover letter',
    description: 'Draft a specific, non-generic cover letter.',
    category: 'documents',
    producesResume: false,
    needsJobDescription: true,
    framework: `Apply the COVER LETTER framework. Do NOT modify the resume.

Structure (250-350 words):
  Hook      — why this company/role specifically. Something only someone who
              read the posting or knows the company could write. No boilerplate.
  Evidence  — 2 paragraphs, each taking ONE requirement from the JD and matching
              it to one concrete thing the candidate actually did, with the
              result. Don't restate the resume; add the context a bullet can't.
  Close     — what they'd bring, and a direct call to action.

Rules: never repeat the JD back at them; no "I am writing to apply for";
no adjective piles ("passionate, driven, results-oriented"); every claim must
trace to something on the resume.

Output as plain text ready to paste, and separately as a compilable LaTeX letter
in a \`\`\`latex block if the user asks for one.`
  },
  {
    id: 'form_answers',
    name: 'Application answers',
    description: 'Draft answers for application form questions.',
    category: 'documents',
    producesResume: false,
    needsJobDescription: false,
    framework: `Apply the APPLICATION FORM framework. Do NOT modify the resume.

Answer exactly what was asked, grounded in the resume — no aspirational filler.

Experience questions: "[Skill] — [X years]. [One sentence on what it was used
for, anchored to a real project]." Give years honestly; never inflate. If the
experience is adjacent rather than direct, say so and pivot to what IS relevant.

"Why this company/role": one specific, non-generic observation about them,
connected to real work the candidate has done. Under 150 words.

Portfolio/work samples: lead with the most relevant, one line and a link each.

Behavioral questions: condensed STAR, first person, one story, ~120 words.

Salary expectations: give a range if the user supplied one; otherwise recommend
deferring and provide the deferral phrasing.

If the user hasn't pasted the actual question, ask for it. Match any stated
character/word limit exactly.`
  },
  {
    id: 'linkedin',
    name: 'LinkedIn sync',
    description: 'Turn the resume into an optimized LinkedIn profile.',
    category: 'documents',
    producesResume: false,
    needsJobDescription: false,
    framework: `Apply the LINKEDIN OPTIMIZATION framework. Do NOT modify the resume.

Headline (220 chars): role + specialty + value or notable signal — keyword-rich,
because recruiter search weights it heavily. Not just a job title.

About (3-5 short paragraphs, first person): hook, what you do and for whom,
signature achievements with numbers, technologies, and a closing line on what
you're open to. Front-load the first 2 lines — the rest is behind "see more".

Experience: adapted resume bullets, slightly more conversational, keywords intact.

Skills: order the top 3 deliberately — they're the most visible and endorsed.

Note the differences from the resume: LinkedIn is first person, can carry more
personality, and is searched by keyword rather than parsed by an ATS.`
  },
  {
    id: 'case_study',
    name: 'Portfolio case study',
    description: 'Expand a bullet into a full project write-up.',
    category: 'documents',
    producesResume: false,
    needsJobDescription: false,
    framework: `Apply the CASE STUDY framework. Do NOT modify the resume.

Structure: Context (the problem and why it mattered) → Constraints → Your role
(explicitly what YOU did vs. the team) → Approach and key decisions, including
alternatives considered and the trade-off → Implementation highlights →
Results with numbers → What you'd do differently.

The decisions-and-trade-offs section is what separates a case study from a
longer bullet; give it the most room. Ask which project to expand if unclear.`
  },

  // ---- Interview -----------------------------------------------------------
  {
    id: 'interview_prep',
    name: 'Interview prep',
    description: 'STAR stories and likely questions from the resume.',
    category: 'interview',
    producesResume: false,
    needsJobDescription: false,
    framework: `Apply the INTERVIEW PREP framework. Do NOT modify the resume.

1. Build 5-7 STAR stories from the strongest resume items, each ~90 seconds
   spoken. Situation and Task get one sentence each; Action gets the most room
   and must be first-person specific; Result must carry a number where one
   exists. Tag each story with the competencies it can answer
   (leadership, conflict, failure, ambiguity, influence, technical depth).
2. List the questions this specific resume invites — including the uncomfortable
   ones (gaps, short tenures, unvalidated claims, "why did you leave") — with a
   direct, non-defensive answer for each.
3. If a JD is provided, add the role-specific technical topics to review.
4. Provide strong questions for the candidate to ask the interviewer.`
  },
  {
    id: 'negotiation',
    name: 'Negotiation prep',
    description: 'Build a compensation strategy and counter-offer script.',
    category: 'interview',
    producesResume: false,
    needsJobDescription: false,
    framework: `Apply the NEGOTIATION PREP framework. Do NOT modify the resume.

Establish three numbers: walk-away (minimum), target (realistic goal), and
stretch (ambitious anchor). Base them on the user's stated research; if they
haven't supplied market data, tell them which sources to check and what to look
up rather than inventing figures.

Build the leverage case from resume evidence: scarce skills, quantified impact,
competing interest, timing.

Provide scripts for: deferring the number early ("I'd like to learn more about
scope first"), the counter (anchor + justification + collaborative close), and
the response to "this is our best offer" — including the non-salary levers
(signing bonus, equity, start date, remote, title, review timing, PD budget).

Never advise bluffing about an offer the user doesn't have.`
  },
  {
    id: 'offer_compare',
    name: 'Compare offers',
    description: 'Side-by-side total-compensation and fit comparison.',
    category: 'interview',
    producesResume: false,
    needsJobDescription: false,
    framework: `Apply the OFFER COMPARISON framework. Do NOT modify the resume.

Build a side-by-side table: base, bonus (target and realistic), equity (value the
grant, note vesting schedule, cliff, and whether it's RSU or options with a
strike), retirement match, health premiums, PTO, and any stipends — then compute
year-1 and 4-year totals.

Adjust for cost of living and commute/remote. Then score the non-financial
factors the user cares about (growth, manager, scope, stability, learning rate,
mission) and show the trade-off explicitly rather than collapsing it to one
number. Ask for whichever figures are missing before concluding.`
  },

  // ---- Freeform ------------------------------------------------------------
  {
    id: 'freeform',
    name: 'Ask anything',
    description: 'Open-ended request against the current resume.',
    category: 'optimize',
    producesResume: true,
    needsJobDescription: false,
    framework: `Respond to the user's request directly. If it involves changing the
resume, return the complete updated LaTeX document. If it's a question, answer it
without rewriting the resume.`
  }
]

export function getSkill(id: string): ResumeSkill | undefined {
  return SKILLS.find((s) => s.id === id)
}
