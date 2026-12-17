import {
  API_REQUEST_TIMEOUT_MS,
  buildApiUrl,
} from '../config/api'

const TOKEN_KEYS = {
  student: 'portal_student_token',
  admin: 'portal_admin_token',
}
const ACTIVE_ROLE_KEY = 'portal_active_role'

export class ApiError extends Error {
  constructor(message, status, data = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.data = data
  }
}

function parseJwtPayload(token) {
  try {
    if (!token || typeof token !== 'string') return null
    const parts = token.split('.')
    if (parts.length !== 3) return null
    const base64 = parts[1].replace(/-/g, '+').replace(/_/g, '/')
    const jsonStr = decodeURIComponent(
      atob(base64)
        .split('')
        .map((c) => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2))
        .join('')
    )
    return JSON.parse(jsonStr)
  } catch {
    return null
  }
}

export function isTokenStructurallyValid(token, expectedRole = null) {
  const payload = parseJwtPayload(token)
  if (!payload || !payload.sub) return false
  if (payload.role !== 'student' && payload.role !== 'admin') return false
  if (expectedRole && payload.role !== expectedRole) return false
  if (typeof payload.exp === 'number' && payload.exp * 1000 <= Date.now()) {
    return false
  }
  return true
}

export function setAuthSession(token, role) {
  if (!token || (role !== 'student' && role !== 'admin')) return
  try {
    const otherRole = role === 'admin' ? 'student' : 'admin'
    localStorage.removeItem(TOKEN_KEYS[otherRole])
    localStorage.setItem(TOKEN_KEYS[role], token)
    localStorage.setItem(ACTIVE_ROLE_KEY, role)
  } catch {
    // ignore storage errors
  }
}

export function clearAuthSession() {
  try {
    localStorage.removeItem(TOKEN_KEYS.student)
    localStorage.removeItem(TOKEN_KEYS.admin)
    localStorage.removeItem(ACTIVE_ROLE_KEY)
  } catch {
    // ignore storage errors
  }
}

export function getAuthToken(expectedRole = null) {
  try {
    const role = expectedRole || localStorage.getItem(ACTIVE_ROLE_KEY)
    if (role !== 'student' && role !== 'admin') return null
    const token = localStorage.getItem(TOKEN_KEYS[role])
    if (!isTokenStructurallyValid(token, role)) {
      localStorage.removeItem(TOKEN_KEYS[role])
      if (!expectedRole && localStorage.getItem(ACTIVE_ROLE_KEY) === role) {
        localStorage.removeItem(ACTIVE_ROLE_KEY)
      }
      return null
    }
    return token
  } catch {
    return null
  }
}

function resolveExpectedRoleForPath(path) {
  if (path.startsWith('/api/admin')) return 'admin'
  if (path.startsWith('/api/student') || path.startsWith('/api/teams')) return 'student'
  return null
}

function isPublicAuthPath(path) {
  return (
    path === '/api/auth/student/login' ||
    path === '/api/auth/admin/login' ||
    path === '/api/auth/logout'
  )
}

function handleUnauthorizedResponse(path) {
  if (isPublicAuthPath(path)) return
  clearAuthSession()
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new Event('portal:unauthorized'))
  }
}

async function fetchWithTimeout(url, fetchOptions, timeoutMs = API_REQUEST_TIMEOUT_MS) {
  const controller = new AbortController()
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs)
  try {
    return await fetch(url, {
      ...fetchOptions,
      signal: fetchOptions.signal || controller.signal,
    })
  } catch (err) {
    if (err?.name === 'AbortError') {
      throw new ApiError(
        'The server took too long to respond. Please try again.',
        408
      )
    }
    throw new ApiError(
      'Unable to reach the server. Please check your connection and backend URL.',
      0
    )
  } finally {
    clearTimeout(timeoutId)
  }
}

async function request(path, options = {}) {
  const url = buildApiUrl(path)
  const isFormData = options.body instanceof FormData
  const expectedRole = options.authRole || resolveExpectedRoleForPath(path)
  const token = isPublicAuthPath(path) ? null : getAuthToken(expectedRole)
  const { timeoutMs, authRole: _authRole, ...fetchOverrides } = options

  const headers = {
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  }

  const res = await fetchWithTimeout(
    url,
    {
      credentials: 'include',
      ...fetchOverrides,
      headers,
    },
    timeoutMs || API_REQUEST_TIMEOUT_MS
  )

  if (!res.ok) {
    if (res.status === 401) {
      handleUnauthorizedResponse(path)
    }
    let message = ''
    let data = null
    try {
      data = await res.json()
      if (typeof data?.detail === 'string') {
        message = data.detail
      } else if (Array.isArray(data?.detail)) {
        message = data.detail
          .map((item) => {
            const loc = Array.isArray(item.loc)
              ? item.loc.filter((x) => x !== 'body').join('.')
              : ''
            return loc ? `${loc}: ${item.msg}` : item.msg
          })
          .join(' | ')
      } else if (typeof data?.message === 'string' && data.message.trim()) {
        message = data.message.trim()
      }
    } catch {
      // non-JSON response body
    }

    if (
      res.status === 502 ||
      res.status === 503 ||
      res.status === 504 ||
      (res.status === 404 && /application not found/i.test(message))
    ) {
      message =
        data?.detail ||
        'Backend server is currently unavailable or offline. Please check that the Railway backend service is running and try again.'
      if (
        res.status === 503 &&
        typeof data?.detail === 'string' &&
        data.detail.includes('Student Portal is currently unavailable') &&
        typeof window !== 'undefined'
      ) {
        window.dispatchEvent(
          new CustomEvent('portal:maintenance', { detail: data.detail })
        )
      }
    } else if (!message) {
      message = `Request failed (${res.status}). Please try again.`
    }

    throw new ApiError(message, res.status, data)
  }

  const contentType = res.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    return res.json()
  }
  return res
}

async function downloadFile(path, fallbackFilename) {
  const url = buildApiUrl(path)
  const expectedRole = resolveExpectedRoleForPath(path)
  const token = getAuthToken(expectedRole)
  const res = await fetchWithTimeout(
    url,
    {
      method: 'GET',
      credentials: 'include',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    },
    60000
  )
  if (!res.ok) {
    if (res.status === 401) {
      handleUnauthorizedResponse(path)
    }
    let message = `Download failed (${res.status})`
    try {
      const data = await res.json()
      if (data?.detail) message = data.detail
    } catch {
      // ignore
    }
    throw new ApiError(message, res.status)
  }

  const blob = await res.blob()
  const disposition = res.headers.get('content-disposition') || ''
  const match = disposition.match(/filename="?([^"]+)"?/i)
  const filename = match ? match[1] : fallbackFilename

  const objectUrl = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = objectUrl
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(objectUrl)
}

export const api = {
  healthCheck: () => request('/api/health'),
  getPortalStatus: () => request('/api/portal/status'),

  // Auth
  studentLogin: (registration_number, password) =>
    request('/api/auth/student/login', {
      method: 'POST',
      body: JSON.stringify({ registration_number, password }),
    }),
  adminLogin: (username, password) =>
    request('/api/auth/admin/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  logout: () =>
    request('/api/auth/logout', {
      method: 'POST',
    }),
  getMe: () => request('/api/auth/me'),

  // Student & Teams
  getStudentProfile: () => request('/api/student/me'),
  verifyTeamMember: (registration_number, student_name = null, expected_group = null) =>
    request('/api/teams/verify-member', {
      method: 'POST',
      body: JSON.stringify({
        registration_number,
        student_name,
        expected_group,
      }),
    }),
  checkTeamContact: ({ registration_number = null, email = null, mobile_number = null }) =>
    request('/api/teams/check-contact', {
      method: 'POST',
      body: JSON.stringify({ registration_number, email, mobile_number }),
    }),
  submitTeam: (payload) =>
    request('/api/teams/submit', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getMyTeam: () => request('/api/teams/my-team'),

  // Admin
  getAdminStats: () => request('/api/admin/stats'),
  getAdminStudents: ({ search = '', section = '', status = '', page = null, page_size = 25 } = {}) => {
    const params = new URLSearchParams()
    if (search) params.set('search', search)
    if (section) params.set('section', section)
    if (status) params.set('status', status)
    if (page !== null && page !== undefined) {
      params.set('page', String(page))
      params.set('page_size', String(page_size))
    }
    const qs = params.toString()
    return request(`/api/admin/students${qs ? `?${qs}` : ''}`)
  },
  addAdminStudent: (payload) =>
    request('/api/admin/students', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  uploadStudentsFile: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return request('/api/admin/students/upload', {
      method: 'POST',
      body: formData,
      timeoutMs: 120000,
    })
  },
  downloadStudentsTemplate: () =>
    downloadFile('/api/admin/students/template', 'students_upload_template.xlsx'),
  getAdminTeams: ({ team_size = '', section = '', search = '', page = null, page_size = 20 } = {}) => {
    const params = new URLSearchParams()
    if (team_size) params.set('team_size', String(team_size))
    if (section) params.set('section', section)
    if (search) params.set('search', search)
    if (page !== null && page !== undefined) {
      params.set('page', String(page))
      params.set('page_size', String(page_size))
    }
    const qs = params.toString()
    return request(`/api/admin/teams${qs ? `?${qs}` : ''}`)
  },
  getAdminTeamDetails: (teamId) => request(`/api/admin/teams/${teamId}`),
  clearAdminTeam: (teamId) =>
    request(`/api/admin/teams/${teamId}/clear`, {
      method: 'POST',
    }),
  testAdminSmtp: (recipient_email = null) =>
    request('/api/admin/smtp/test', {
      method: 'POST',
      body: JSON.stringify(recipient_email ? { recipient_email } : {}),
      timeoutMs: 120000,
    }),
  getAdminEmails: ({ status = '', team_id = '' } = {}) => {
    const params = new URLSearchParams()
    if (status) params.set('status', status)
    if (team_id) params.set('team_id', String(team_id))
    const qs = params.toString()
    return request(`/api/admin/emails${qs ? `?${qs}` : ''}`)
  },
  sendTeamEmails: (teamId) =>
    request(`/api/admin/teams/${teamId}/emails/send`, {
      method: 'POST',
      timeoutMs: 120000,
    }),
  sendAllTeamEmails: () =>
    request('/api/admin/emails/send-all', {
      method: 'POST',
      timeoutMs: 120000,
    }),
  retryTeamEmails: (teamId) =>
    request(`/api/admin/teams/${teamId}/emails/retry`, {
      method: 'POST',
      timeoutMs: 120000,
    }),
  retryFailedEmails: () =>
    request('/api/admin/emails/retry-failed', {
      method: 'POST',
      timeoutMs: 120000,
    }),
  downloadExcelReport: (filename) =>
    downloadFile(`/api/admin/reports/${filename}`, filename),
  downloadAllReportsZip: () =>
    downloadFile('/api/admin/reports/all/zip', 'College_Team_Reports.zip'),
  getAdminServerStatus: () => request('/api/admin/server/status'),
  startAdminServer: () =>
    request('/api/admin/server/start', {
      method: 'POST',
      timeoutMs: 30000,
    }),
  stopAdminServer: () =>
    request('/api/admin/server/stop', {
      method: 'POST',
      timeoutMs: 30000,
    }),
}
