// Formati all'italiana per numeri, spazio, durate e date.

const nf = new Intl.NumberFormat('it-IT')

export function num (n) {
  return nf.format(n || 0)
}

export function bytes (n) {
  if (!n && n !== 0) return ''
  const units = ['byte', 'KB', 'MB', 'GB', 'TB']
  let v = n
  let i = 0
  while (v >= 1024 && i < units.length - 1) { v /= 1024; i++ }
  const digits = v >= 100 || i < 2 ? 0 : v >= 10 ? 1 : 2
  return `${v.toLocaleString('it-IT', { maximumFractionDigits: digits })} ${units[i]}`
}

export function duration (seconds) {
  if (!seconds) return ''
  const m = Math.round(seconds / 60)
  if (m < 60) return `${m} min`
  return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')} min`
}

// Le date del database sono in UTC: «YYYY-MM-DD HH:MM:SS»
export function parseUtc (s) {
  if (!s) return null
  return new Date(s.replace(' ', 'T') + 'Z')
}

export function when (s) {
  const d = parseUtc(s)
  if (!d) return 'mai'
  const now = new Date()
  const time = d.toLocaleTimeString('it-IT', { hour: '2-digit', minute: '2-digit' })
  const sameDay = (a, b) => a.toDateString() === b.toDateString()
  const yesterday = new Date(now)
  yesterday.setDate(now.getDate() - 1)
  if (sameDay(d, now)) return `oggi alle ${time}`
  if (sameDay(d, yesterday)) return `ieri alle ${time}`
  return d.toLocaleDateString('it-IT', { day: 'numeric', month: 'long', year: d.getFullYear() === now.getFullYear() ? undefined : 'numeric' })
}

export function plural (n, one, many) {
  return `${num(n)} ${n === 1 ? one : many}`
}

export function diskCounts (d) {
  const parts = []
  if (d.n_film) parts.push(`${num(d.n_film)} film`)
  if (d.n_episodi) parts.push(`${plural(d.n_serie, 'serie', 'serie')} (${plural(d.n_episodi, 'episodio', 'episodi')})`)
  if (d.n_brani) parts.push(plural(d.n_brani, 'brano', 'brani'))
  return parts.join(' · ')
}

export function resolution (w, h) {
  if (!w || !h) return ''
  if (h >= 2000) return '4K'
  if (h >= 1000) return 'Full HD'
  if (h >= 700) return 'HD'
  return 'DVD / SD'
}

// 4352 → «1:12:32»
export function clock (seconds) {
  const t = Math.max(0, Math.floor(seconds || 0))
  const h = Math.floor(t / 3600)
  const m = Math.floor((t % 3600) / 60)
  const s = t % 60
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`
}

export function openedMessage (res, what = 'Il film') {
  return res && res.lettore === 'cineteca'
    ? `${what} si apre nel lettore di Cineteca…`
    : `${what} si apre con il lettore di Windows…`
}
