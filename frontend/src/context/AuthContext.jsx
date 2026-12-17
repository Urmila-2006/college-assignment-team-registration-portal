import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react'
import {
  api,
  clearAuthSession,
  getAuthToken,
  setAuthSession,
} from '../services/api'

const AuthContext = createContext(null)

const DEFAULT_PORTAL_STATUS = {
  portal_status: 'RUNNING',
  available: true,
  message: null,
}

function clearAllTeamDrafts() {
  try {
    for (const store of [window.sessionStorage, window.localStorage]) {
      if (!store) continue
      const keysToRemove = []
      for (let i = 0; i < store.length; i += 1) {
        const k = store.key(i)
        if (k && k.startsWith('college_team_draft_')) {
          keysToRemove.push(k)
        }
      }
      keysToRemove.forEach((k) => store.removeItem(k))
    }
  } catch {
    // ignore storage errors
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [authError, setAuthError] = useState('')
  const [portalStatus, setPortalStatus] = useState(DEFAULT_PORTAL_STATUS)
  const lastStatusCheckRef = useRef(0)

  const checkPortalStatus = useCallback(async (force = false) => {
    const now = Date.now()
    if (!force && lastStatusCheckRef.current > 0 && now - lastStatusCheckRef.current < 5000) {
      return null
    }
    try {
      const statusRes = await api.getPortalStatus()
      lastStatusCheckRef.current = Date.now()
      setPortalStatus(statusRes)
      return statusRes
    } catch {
      return null
    }
  }, [])

  const refreshSession = useCallback(async () => {
    await checkPortalStatus()
    const token = getAuthToken()
    if (!token) {
      setUser(null)
      setAuthError('')
      setLoading(false)
      return null
    }
    try {
      const me = await api.getMe()
      setUser(me)
      setAuthError('')
      return me
    } catch (err) {
      if (err?.status === 401 || err?.status === 403) {
        clearAuthSession()
        setUser(null)
        setAuthError('')
      } else if (
        err?.status === 503 &&
        err?.message?.includes('Student Portal is currently unavailable')
      ) {
        setPortalStatus({
          portal_status: 'STOPPED',
          available: false,
          message: err.message,
        })
        setAuthError('')
      } else {
        setAuthError(err?.message || 'Unable to verify session with server.')
      }
      return null
    } finally {
      setLoading(false)
    }
  }, [checkPortalStatus])

  useEffect(() => {
    refreshSession()
  }, [refreshSession])

  useEffect(() => {
    const handleUnauthorized = () => {
      clearAuthSession()
      setUser(null)
    }
    const handleMaintenance = (evt) => {
      setPortalStatus({
        portal_status: 'STOPPED',
        available: false,
        message:
          evt?.detail ||
          'The Student Portal is currently unavailable. Please contact the administrator or try again later.',
      })
    }
    window.addEventListener('portal:unauthorized', handleUnauthorized)
    window.addEventListener('portal:maintenance', handleMaintenance)
    return () => {
      window.removeEventListener('portal:unauthorized', handleUnauthorized)
      window.removeEventListener('portal:maintenance', handleMaintenance)
    }
  }, [])

  const loginStudent = useCallback(async (registrationNumber, password) => {
    clearAuthSession()
    clearAllTeamDrafts()
    const res = await api.studentLogin(registrationNumber, password)
    if (res.access_token) {
      setAuthSession(res.access_token, 'student')
    }
    setUser(res.user)
    setPortalStatus(DEFAULT_PORTAL_STATUS)
    return res.user
  }, [])

  const loginAdmin = useCallback(async (username, password) => {
    clearAuthSession()
    const res = await api.adminLogin(username, password)
    if (res.access_token) {
      setAuthSession(res.access_token, 'admin')
    }
    setUser(res.user)
    return res.user
  }, [])

  const logout = useCallback(async () => {
    try {
      await api.logout()
    } finally {
      clearAuthSession()
      clearAllTeamDrafts()
      setUser(null)
    }
  }, [])

  const value = useMemo(
    () => ({
      user,
      loading,
      authError,
      portalStatus,
      checkPortalStatus,
      refreshSession,
      loginStudent,
      loginAdmin,
      logout,
    }),
    [
      user,
      loading,
      authError,
      portalStatus,
      checkPortalStatus,
      refreshSession,
      loginStudent,
      loginAdmin,
      logout,
    ]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider')
  }
  return ctx
}
