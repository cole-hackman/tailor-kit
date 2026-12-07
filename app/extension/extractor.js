// This function is injected into the active tab via chrome.scripting.
// It must be fully self-contained (no external references) because it runs
// in the page's isolated world. It returns a normalized job object.
export function extractJobPosting() {
  // ---- Minimal HTML -> Markdown converter ----
  function htmlToMarkdown(root) {
    const lines = []
    let listDepth = 0

    function text(node) {
      return (node.textContent || '').replace(/\s+/g, ' ').trim()
    }

    function walk(node) {
      for (const child of node.childNodes) {
        if (child.nodeType === Node.TEXT_NODE) {
          const t = child.textContent.replace(/\s+/g, ' ')
          if (t.trim()) lines.push({ type: 'inline', text: t })
          continue
        }
        if (child.nodeType !== Node.ELEMENT_NODE) continue
        const tag = child.tagName.toLowerCase()
        if (['script', 'style', 'noscript', 'svg', 'button'].includes(tag)) continue

        if (/^h[1-6]$/.test(tag)) {
          const level = Number(tag[1])
          lines.push({ type: 'block', text: '\n' + '#'.repeat(Math.min(level + 1, 6)) + ' ' + text(child) + '\n' })
        } else if (tag === 'li') {
          lines.push({ type: 'block', text: '  '.repeat(Math.max(0, listDepth - 1)) + '- ' + text(child) })
        } else if (tag === 'ul' || tag === 'ol') {
          listDepth++
          walk(child)
          listDepth--
          lines.push({ type: 'block', text: '' })
        } else if (tag === 'br') {
          lines.push({ type: 'block', text: '' })
        } else if (['p', 'div', 'section', 'span'].includes(tag)) {
          const before = lines.length
          walk(child)
          if (lines.length > before && tag === 'p') lines.push({ type: 'block', text: '' })
        } else if (['strong', 'b'].includes(tag)) {
          const t = text(child)
          if (t) lines.push({ type: 'inline', text: '**' + t + '** ' })
        } else if (['em', 'i'].includes(tag)) {
          const t = text(child)
          if (t) lines.push({ type: 'inline', text: '_' + t + '_ ' })
        } else if (tag === 'a') {
          const t = text(child)
          const href = child.getAttribute('href')
          if (t) lines.push({ type: 'inline', text: href ? `[${t}](${href}) ` : t + ' ' })
        } else {
          walk(child)
        }
      }
    }

    walk(root)

    // Stitch inline runs together, keep blocks on their own line.
    let md = ''
    let buffer = ''
    for (const l of lines) {
      if (l.type === 'inline') {
        buffer += l.text
      } else {
        if (buffer.trim()) {
          md += buffer.trim() + '\n'
          buffer = ''
        }
        md += l.text + '\n'
      }
    }
    if (buffer.trim()) md += buffer.trim() + '\n'
    return md.replace(/\n{3,}/g, '\n\n').trim()
  }

  // ---- 1) Prefer schema.org JobPosting JSON-LD (most job boards ship it) ----
  let title = ''
  let company = ''
  let location = ''
  let descriptionHtml = ''

  const ldNodes = document.querySelectorAll('script[type="application/ld+json"]')
  for (const node of ldNodes) {
    let data
    try {
      data = JSON.parse(node.textContent)
    } catch {
      continue
    }
    const candidates = Array.isArray(data) ? data : data['@graph'] ? data['@graph'] : [data]
    for (const c of candidates) {
      const type = c && c['@type']
      const isJob = type === 'JobPosting' || (Array.isArray(type) && type.includes('JobPosting'))
      if (!isJob) continue
      title = c.title || title
      if (c.hiringOrganization) {
        company = c.hiringOrganization.name || (typeof c.hiringOrganization === 'string' ? c.hiringOrganization : company)
      }
      if (c.jobLocation) {
        const loc = Array.isArray(c.jobLocation) ? c.jobLocation[0] : c.jobLocation
        const addr = loc && (loc.address || loc)
        if (addr) {
          location = [addr.addressLocality, addr.addressRegion, addr.addressCountry]
            .filter(Boolean)
            .join(', ')
        }
      }
      descriptionHtml = c.description || descriptionHtml
    }
  }

  let markdown = ''
  if (descriptionHtml) {
    const holder = document.createElement('div')
    holder.innerHTML = descriptionHtml
    markdown = htmlToMarkdown(holder)
  }

  // ---- 2) Fallback: heuristic main-content extraction ----
  if (!markdown) {
    const selectors = [
      '[class*="job-description"]',
      '[class*="jobDescription"]',
      '[data-testid*="jobDescription"]',
      '#job-details',
      '[class*="description__text"]',
      'article',
      'main'
    ]
    let best = null
    let bestLen = 0
    for (const sel of selectors) {
      for (const el of document.querySelectorAll(sel)) {
        const len = (el.textContent || '').length
        if (len > bestLen) {
          best = el
          bestLen = len
        }
      }
      if (best) break
    }
    if (best) markdown = htmlToMarkdown(best)
  }

  // ---- 3) Fallbacks for title/company ----
  if (!title) {
    title =
      document.querySelector('h1')?.textContent?.trim() ||
      document.title ||
      ''
  }
  if (!company) {
    company =
      document.querySelector('meta[property="og:site_name"]')?.getAttribute('content') ||
      ''
  }

  return {
    url: window.location.href,
    title: (title || '').trim().slice(0, 300),
    company: (company || '').trim().slice(0, 200),
    location: (location || '').trim().slice(0, 200),
    markdown: markdown.slice(0, 200000)
  }
}
