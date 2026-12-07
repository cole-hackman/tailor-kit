// Service worker: talks to the desktop app's localhost bridge.

const DEFAULTS = {
  bridgeUrl: 'http://127.0.0.1:47615',
  token: ''
}

async function getConfig() {
  const stored = await chrome.storage.sync.get(DEFAULTS)
  return { ...DEFAULTS, ...stored }
}

async function ping() {
  const { bridgeUrl } = await getConfig()
  try {
    const res = await fetch(`${bridgeUrl}/ping`, { method: 'GET' })
    if (!res.ok) return { ok: false }
    const data = await res.json()
    return { ok: data && data.app === 'latex-resume-studio' }
  } catch {
    return { ok: false }
  }
}

async function capture(job) {
  const { bridgeUrl, token } = await getConfig()
  if (!token) {
    return { ok: false, error: 'No pairing token set. Open the extension options.' }
  }
  try {
    const res = await fetch(`${bridgeUrl}/capture`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Capture-Token': token
      },
      body: JSON.stringify(job)
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      return { ok: false, error: data.error || `HTTP ${res.status}` }
    }
    return { ok: true, id: data.id }
  } catch (err) {
    return {
      ok: false,
      error:
        'Could not reach the app. Is LaTeX Resume Studio running with the bridge enabled?'
    }
  }
}

/** Authenticated GET against the desktop app's bridge. */
async function get(path) {
  const { bridgeUrl, token } = await getConfig()
  if (!token) {
    return { ok: false, error: 'No pairing token set. Open the extension options.' }
  }
  try {
    const res = await fetch(`${bridgeUrl}${path}`, {
      headers: { 'X-Capture-Token': token }
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) return { ok: false, error: data.error || `HTTP ${res.status}` }
    return data
  } catch {
    return {
      ok: false,
      error: 'Could not reach the app. Is LaTeX Resume Studio running?'
    }
  }
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg.type === 'ping') {
    ping().then(sendResponse)
    return true
  }
  if (msg.type === 'capture') {
    capture(msg.job).then(sendResponse)
    return true
  }
  if (msg.type === 'profile') {
    get(msg.resumeId ? `/profile?resumeId=${encodeURIComponent(msg.resumeId)}` : '/profile').then(sendResponse)
    return true
  }
  if (msg.type === 'applications') {
    get('/applications').then(sendResponse)
    return true
  }
  if (msg.type === 'resumes') {
    get('/resumes').then(sendResponse)
    return true
  }
  return false
})

// Right-click a selection on any page → send it as a job description.
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: 'capture-selection',
    title: 'Send selection to LaTeX Resume Studio',
    contexts: ['selection']
  })
})

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId !== 'capture-selection' || !info.selectionText) return
  void capture({
    url: tab?.url ?? '',
    title: tab?.title ?? '',
    company: '',
    location: '',
    markdown: info.selectionText
  })
})

// Keyboard shortcut → autofill the current page.
chrome.commands?.onCommand.addListener(async (command) => {
  if (command !== 'autofill') return
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })
  if (!tab?.id) return
  const result = await get('/profile')
  if (!result.ok) return
  const { autofillForm } = await import('./autofill.js')
  await chrome.scripting.executeScript({
    target: { tabId: tab.id },
    func: autofillForm,
    args: [result.profile, {}]
  })
})
