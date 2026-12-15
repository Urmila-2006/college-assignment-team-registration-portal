function normalizeBaseUrl(rawValue) {
  const trimmed = (rawValue || '').trim().replace(/\/+$/, '')
  if (!trimmed) return ''
  if (/^https?:\/\//i.test(trimmed)) return trimmed
  const scheme =
    trimmed.startsWith('localhost') || trimmed.startsWith('127.0.0.1')
      ? 'http://'
      : 'https://'
  return `${scheme}${trimmed}`
}

export const API_BASE_URL = normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL)
export const API_REQUEST_TIMEOUT_MS = Number(
  import.meta.env.VITE_API_TIMEOUT_MS || 30000
)
export const PORTAL_CONTACT_EMAIL = (
  import.meta.env.VITE_CONTACT_EMAIL || ''
).trim()

if (import.meta.env.PROD && !API_BASE_URL) {
  console.warn(
    'VITE_API_BASE_URL is not configured for production. Set it in your Railway frontend service environment variables.'
  )
}

export function buildApiUrl(path) {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  return `${API_BASE_URL}${normalizedPath}`
}
