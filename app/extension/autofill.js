// Injected into the active tab to fill an application form from the profile
// the desktop app supplies. Self-contained — it runs in the page's isolated
// world and receives the profile as an argument.
export function autofillForm(profile, options) {
  const opts = options || {}
  const dryRun = Boolean(opts.dryRun)

  // ---- React/Vue-safe value setting ---------------------------------------
  // Controlled inputs ignore a plain `el.value = x` because the framework's
  // state never learns about it. Calling the *native* setter and then firing
  // the events the framework listens for makes the change stick.
  function setValue(el, value) {
    const proto =
      el instanceof HTMLTextAreaElement
        ? HTMLTextAreaElement.prototype
        : HTMLInputElement.prototype
    const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set
    if (setter) setter.call(el, value)
    else el.value = value
    el.dispatchEvent(new Event('input', { bubbles: true }))
    el.dispatchEvent(new Event('change', { bubbles: true }))
    el.dispatchEvent(new Event('blur', { bubbles: true }))
  }

  // ---- Field identification ------------------------------------------------
  /** Every piece of text that might describe this field. */
  function describe(el) {
    const bits = [
      el.name,
      el.id,
      el.getAttribute('aria-label'),
      el.getAttribute('placeholder'),
      el.getAttribute('data-testid'),
      el.getAttribute('autocomplete')
    ]
    // <label for=id>
    if (el.id) {
      const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`)
      if (lbl) bits.push(lbl.textContent)
    }
    // Wrapping <label>
    const wrap = el.closest('label')
    if (wrap) bits.push(wrap.textContent)
    // Nearest preceding label-ish element in the same field group
    const group = el.closest('div,fieldset,section,li')
    if (group) {
      const lab = group.querySelector('label,legend,.label,[class*="label"]')
      if (lab && !lab.contains(el)) bits.push(lab.textContent)
    }
    return bits
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
      .replace(/\s+/g, ' ')
      .slice(0, 400)
  }

  // Ordered: the first rule that matches wins, so put specific before generic.
  // `not` guards against false positives (e.g. "company name" vs "first name").
  const RULES = [
    { key: 'firstName', any: ['first name', 'firstname', 'given name', 'legal first'], not: ['company', 'school', 'reference'] },
    { key: 'lastName', any: ['last name', 'lastname', 'family name', 'surname', 'legal last'], not: ['company', 'school', 'reference'] },
    { key: 'fullName', any: ['full name', 'your name', 'legal name', 'candidate name'], not: ['company', 'school', 'user name', 'username'] },
    { key: 'email', any: ['email', 'e-mail'], not: ['confirm', 'reference', 'manager'] },
    { key: 'phone', any: ['phone', 'mobile', 'telephone', 'cell'], not: ['country code', 'extension'] },
    { key: 'linkedin', any: ['linkedin'] },
    { key: 'github', any: ['github', 'git hub'] },
    { key: 'website', any: ['website', 'portfolio', 'personal site', 'web site', 'blog', 'other url'] },
    { key: 'city', any: ['city', 'town'], not: ['citizenship'] },
    { key: 'state', any: ['state', 'province', 'region'], not: ['statement', 'united states'] },
    { key: 'location', any: ['location', 'address', 'where are you based', 'current location'] },
    { key: 'school', any: ['school', 'university', 'college', 'institution'] },
    { key: 'degree', any: ['degree', 'major', 'field of study', 'discipline'] },
    { key: 'gradDate', any: ['graduation', 'grad date', 'end date of education', 'expected graduation'] },
    { key: 'currentCompany', any: ['current company', 'current employer', 'employer', 'company'], not: ['why', 'about'] },
    { key: 'currentTitle', any: ['current title', 'job title', 'current role', 'position title', 'title'], not: ['mr', 'mrs', 'salutation'] },
    { key: 'skills', any: ['skills', 'technologies', 'technical skills'] }
  ]

  function matchKey(desc) {
    for (const rule of RULES) {
      if (rule.not && rule.not.some((n) => desc.includes(n))) continue
      if (rule.any.some((a) => desc.includes(a))) return rule.key
    }
    return null
  }

  // ---- Collect fillable controls -------------------------------------------
  const SKIP_TYPES = new Set([
    'hidden', 'submit', 'button', 'reset', 'image', 'file',
    'password', 'checkbox', 'radio', 'range', 'color'
  ])

  function visible(el) {
    if (!el.isConnected) return false
    const s = getComputedStyle(el)
    if (s.display === 'none' || s.visibility === 'hidden' || s.opacity === '0') return false
    const r = el.getBoundingClientRect()
    return r.width > 0 && r.height > 0
  }

  const controls = [...document.querySelectorAll('input, textarea')].filter(
    (el) =>
      !SKIP_TYPES.has((el.type || 'text').toLowerCase()) &&
      !el.disabled &&
      !el.readOnly &&
      visible(el)
  )

  const filled = []
  const skipped = []
  const usedKeys = new Set()

  for (const el of controls) {
    const desc = describe(el)
    if (!desc) continue
    const key = matchKey(desc)
    if (!key) continue

    const value = profile[key]
    if (!value || typeof value !== 'string') continue

    // Don't clobber something the user already typed.
    if (el.value && el.value.trim()) {
      skipped.push({ key, reason: 'already filled' })
      continue
    }
    // A page can repeat the same field (e.g. two "email"); fill the first only,
    // except for fields that legitimately recur across repeated sections.
    const repeatable = ['currentCompany', 'currentTitle', 'school', 'degree']
    if (usedKeys.has(key) && !repeatable.includes(key)) continue

    if (!dryRun) {
      setValue(el, value)
      el.style.outline = '2px solid #6d8bff'
      el.style.outlineOffset = '1px'
      setTimeout(() => {
        el.style.outline = ''
        el.style.outlineOffset = ''
      }, 2500)
    }
    usedKeys.add(key)
    filled.push({ key, value: String(value).slice(0, 60) })
  }

  return {
    filled,
    skipped,
    scanned: controls.length,
    url: window.location.href
  }
}
