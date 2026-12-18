// Il gettone arriva nell'indirizzo aperto dalla finestra (?t=...): lo teniamo in
// sessionStorage e lo togliamo dalla barra, poi lo mandiamo in ogni chiamata /api.
const KEY = 'cineteca-gettone'
let token = ''

export function initToken () {
  const params = new URLSearchParams(window.location.search)
  const fromUrl = params.get('t')
  try {
    if (fromUrl) sessionStorage.setItem(KEY, fromUrl)
    token = fromUrl || sessionStorage.getItem(KEY) || ''
  } catch {
    token = fromUrl || ''
  }
  if (fromUrl) {
    params.delete('t')
    const rest = params.toString()
    window.history.replaceState(null, '', window.location.pathname + (rest ? `?${rest}` : '') + window.location.hash)
  }
}

export class ApiError extends Error {
  constructor (message, status) {
    super(message)
    this.status = status
  }
}

async function request (method, path, body) {
  const res = await fetch(`/api${path}`, {
    method,
    headers: { 'X-Cineteca': token, ...(body ? { 'Content-Type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined
  })
  let data = null
  try { data = await res.json() } catch { data = null }
  if (!res.ok) {
    const detail = data && typeof data.detail === 'string' ? data.detail : `Errore ${res.status}`
    throw new ApiError(detail, res.status)
  }
  return data
}

export const api = {
  get: (path) => request('GET', path),
  put: (path, body) => request('PUT', path, body),
  post: (path, body) => request('POST', path, body),
  patch: (path, body) => request('PATCH', path, body),
  del: (path) => request('DELETE', path)
}
