import { extractJobPosting } from './extractor.js'
import { autofillForm } from './autofill.js'

const $ = (id) => document.getElementById(id)
let currentJob = null
let profile = null

async function activeTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })
  return tab
}

function show(view) {
  for (const v of ['capture', 'autofill']) {
    $(`view-${v}`).style.display = v === view ? 'block' : 'none'
    $(`tab-${v}`).classList.toggle('active', v === view)
  }
}

async function checkConnection() {
  const res = await chrome.runtime.sendMessage({ type: 'ping' })
  const ok = res && res.ok
  $('dot').className = `dot ${ok ? 'on' : 'off'}`
  $('conn').textContent = ok ? 'connected' : 'app not found'
  return ok
}

// ---- Already-applied detection --------------------------------------------

function sameJob(appUrl, pageUrl) {
  if (!appUrl || !pageUrl) return false
  try {
    const a = new URL(appUrl)
    const b = new URL(pageUrl)
    if (a.host !== b.host) return false
    // Compare paths ignoring trailing slashes; many boards add tracking params.
    return a.pathname.replace(/\/$/, '') === b.pathname.replace(/\/$/, '')
  } catch {
    return appUrl === pageUrl
  }
}

async function checkAlreadyApplied(pageUrl, company) {
  const res = await chrome.runtime.sendMessage({ type: 'applications' })
  if (!res?.ok) return
  const byUrl = res.applications.find((a) => sameJob(a.jobUrl, pageUrl))
  const byCompany =
    !byUrl && company
      ? res.applications.find(
          (a) => a.company && a.company.toLowerCase() === company.toLowerCase()
        )
      : null
  const hit = byUrl || byCompany
  if (!hit) return
  const el = $('applied')
  el.style.display = 'block'
  el.textContent = byUrl
    ? `✓ Already tracked — status: ${hit.status.replace('_', ' ')}`
    : `You've applied to ${hit.company} before (${hit.title || 'role'}) — status: ${hit.status.replace('_', ' ')}`
  el.className = byUrl ? 'banner warn' : 'banner info'
}

// ---- Capture ---------------------------------------------------------------

async function extract() {
  const tab = await activeTab()
  if (!tab?.id) return
  try {
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: extractJobPosting
    })
    currentJob = result
    $('jobTitle').textContent = result.title || 'Untitled job'
    $('jobMeta').textContent = [result.company, result.location].filter(Boolean).join(' · ')
    $('preview').textContent = result.markdown
      ? result.markdown.slice(0, 500) + (result.markdown.length > 500 ? '…' : '')
      : 'No description detected. You can still send the URL.'
    $('send').disabled = false
    populateResumeSelect('tailorResume').then((has) => {
      $('tailor').disabled = !has
    })
    void checkAlreadyApplied(result.url, result.company)
  } catch (err) {
    $('jobTitle').textContent = 'Cannot read this page'
    $('preview').textContent = String(err)
  }
}

$('tailor').addEventListener('click', async () => {
  if (!currentJob) return
  const btn = $('tailor')
  btn.disabled = true
  $('status').textContent = 'Sending to app…'
  $('status').className = 'status'
  const res = await chrome.runtime.sendMessage({
    type: 'capture',
    job: {
      ...currentJob,
      autoTailor: true,
      resumeId: $('tailorResume').value || undefined
    }
  })
  if (res?.ok) {
    $('status').textContent =
      '⚡ Tailoring in the app — it will save a draft and track this job.'
    $('status').className = 'status ok'
    setTimeout(() => window.close(), 1600)
  } else {
    $('status').textContent = '✗ ' + (res?.error || 'Failed to start')
    $('status').className = 'status err'
    btn.disabled = false
  }
})

$('send').addEventListener('click', async () => {
  if (!currentJob) return
  $('send').disabled = true
  $('status').textContent = 'Sending…'
  $('status').className = 'status'
  const res = await chrome.runtime.sendMessage({ type: 'capture', job: currentJob })
  if (res?.ok) {
    $('status').textContent = '✓ Sent to LaTeX Resume Studio'
    $('status').className = 'status ok'
    setTimeout(() => window.close(), 900)
  } else {
    $('status').textContent = '✗ ' + (res?.error || 'Failed to send')
    $('status').className = 'status err'
    $('send').disabled = false
  }
})

// ---- Autofill --------------------------------------------------------------

/** Fill a <select> with the app's resumes. Returns true if any were found. */
async function populateResumeSelect(id) {
  const res = await chrome.runtime.sendMessage({ type: 'resumes' })
  const sel = $(id)
  sel.innerHTML = ''
  if (!res?.ok || !res.resumes?.length) {
    sel.innerHTML = '<option value="">No resumes found</option>'
    return false
  }
  for (const r of res.resumes) {
    const o = document.createElement('option')
    o.value = r.id
    o.textContent = r.role ? `${r.name} (${r.role})` : r.name
    sel.appendChild(o)
  }
  return true
}

async function loadResumes() {
  return populateResumeSelect('resumeSel')
}

async function loadProfile() {
  const resumeId = $('resumeSel').value || undefined
  const res = await chrome.runtime.sendMessage({ type: 'profile', resumeId })
  if (!res?.ok) {
    $('fillStatus').textContent = '✗ ' + (res?.error || 'Could not load profile')
    $('fillStatus').className = 'status err'
    profile = null
    return
  }
  profile = res.profile
  $('profileSummary').textContent =
    `${profile.fullName} · ${profile.email} · ${profile.experience.length} roles`
  $('doFill').disabled = false
  $('preview2').disabled = false
}

async function runFill(dryRun) {
  if (!profile) return
  const tab = await activeTab()
  if (!tab?.id) return
  try {
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: autofillForm,
      args: [profile, { dryRun }]
    })
    const list = $('fillResult')
    list.innerHTML = ''
    if (!result.filled.length) {
      $('fillStatus').textContent = `No matching fields found (scanned ${result.scanned})`
      $('fillStatus').className = 'status err'
      return
    }
    $('fillStatus').textContent = dryRun
      ? `${result.filled.length} field(s) would be filled — scanned ${result.scanned}`
      : `✓ Filled ${result.filled.length} of ${result.scanned} field(s)`
    $('fillStatus').className = dryRun ? 'status' : 'status ok'
    for (const f of result.filled) {
      const row = document.createElement('div')
      row.className = 'fillrow'
      row.innerHTML = `<span class="k">${f.key}</span><span class="v"></span>`
      row.querySelector('.v').textContent = f.value
      list.appendChild(row)
    }
    if (result.skipped.length) {
      const note = document.createElement('div')
      note.className = 'meta'
      note.style.marginTop = '6px'
      note.textContent = `${result.skipped.length} left alone (already filled)`
      list.appendChild(note)
    }
  } catch (err) {
    $('fillStatus').textContent = '✗ ' + String(err).slice(0, 120)
    $('fillStatus').className = 'status err'
  }
}

$('doFill').addEventListener('click', () => runFill(false))
$('preview2').addEventListener('click', () => runFill(true))
$('resumeSel').addEventListener('change', loadProfile)

$('tab-capture').addEventListener('click', () => show('capture'))
$('tab-autofill').addEventListener('click', async () => {
  show('autofill')
  if (!profile) {
    await loadResumes()
    await loadProfile()
  }
})

$('options').addEventListener('click', (e) => {
  e.preventDefault()
  chrome.runtime.openOptionsPage()
})

;(async () => {
  await checkConnection()
  await extract()
})()
