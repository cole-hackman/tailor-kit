const DEFAULTS = { bridgeUrl: 'http://127.0.0.1:47615', token: '' }

async function load() {
  const cfg = await chrome.storage.sync.get(DEFAULTS)
  document.getElementById('bridgeUrl').value = cfg.bridgeUrl || DEFAULTS.bridgeUrl
  document.getElementById('token').value = cfg.token || ''
}

document.getElementById('save').addEventListener('click', async () => {
  const bridgeUrl =
    document.getElementById('bridgeUrl').value.trim() || DEFAULTS.bridgeUrl
  const token = document.getElementById('token').value.trim()
  await chrome.storage.sync.set({ bridgeUrl, token })
  const saved = document.getElementById('saved')
  saved.textContent = '✓ Saved'
  setTimeout(() => (saved.textContent = ''), 1500)
})

load()
