const PRODUCTION_API_ORIGIN = 'https://backend-production-0ef31052.up.railway.app'

function isLocalHostname(url) {
  return /^https?:\/\/(localhost|127\.0\.0\.1|0\.0\.0\.0)(:\d+)?(\/|$)/i.test(url)
}

function normalizeBaseUrl(rawValue) {
  let trimmed = (rawValue || '').trim().replace(/\/+$/, '')
  if (!trimmed) return ''
  if (!/^https?:\/\//i.test(trimmed)) {
    const scheme = isLocalHostname(`http://${trimmed}`) ? 'http://' : 'https://'
    trimmed = `${scheme}${trimmed}`
  }
  return trimmed.replace(/\/api$/i, '').replace(/\/+$/, '')
}

const rawConfiguredUrl =
  import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL || ''
const normalizedConfigured = normalizeBaseUrl(rawConfiguredUrl)

// Never allow a localhost API base URL to ship in a production bundle
const resolvedBaseUrl =
  import.meta.env.PROD && (!normalizedConfigured || isLocalHostname(normalizedConfigured))
    ? PRODUCTION_API_ORIGIN
    : normalizedConfigured

export const API_BASE_URL = resolvedBaseUrl
export const API_REQUEST_TIMEOUT_MS = Number(
  import.meta.env.VITE_API_TIMEOUT_MS || 30000
)
export const PORTAL_CONTACT_EMAIL = (
  import.meta.env.VITE_CONTACT_EMAIL || ''
).trim()

export function buildApiUrl(path) {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  return `${API_BASE_URL}${normalizedPath}`
}
