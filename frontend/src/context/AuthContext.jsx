import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import {
  api,
  clearAuthSession,
  getAuthToken,
  setAuthSession,
} from '../services/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [authError, setAuthError] = useState('')

  const refreshSession = useCallback(async () => {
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
      } else {
        setAuthError(err?.message || 'Unable to verify session with server.')
      }
      return null
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refreshSession()
  }, [refreshSession])

  useEffect(() => {
    const handleUnauthorized = () => {
      clearAuthSession()
      setUser(null)
    }
    window.addEventListener('portal:unauthorized', handleUnauthorized)
    return () => window.removeEventListener('portal:unauthorized', handleUnauthorized)
  }, [])

  const loginStudent = async (registrationNumber, password) => {
    clearAuthSession()
    const res = await api.studentLogin(registrationNumber, password)
    if (res.access_token) {
      setAuthSession(res.access_token, 'student')
    }
    setUser(res.user)
    return res.user
  }

  const loginAdmin = async (username, password) => {
    clearAuthSession()
    const res = await api.adminLogin(username, password)
    if (res.access_token) {
      setAuthSession(res.access_token, 'admin')
    }
    setUser(res.user)
    return res.user
  }

  const logout = async () => {
    try {
      await api.logout()
    } finally {
      clearAuthSession()
      setUser(null)
    }
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        authError,
        refreshSession,
        loginStudent,
        loginAdmin,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider')
  }
  return ctx
}
