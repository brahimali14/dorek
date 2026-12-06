import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api, { tokens } from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const { i18n } = useTranslation()
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(!!tokens.access)

  const loadMe = useCallback(async () => {
    try {
      const { data } = await api.get('/auth/me/')
      setUser(data)
      return data
    } catch {
      tokens.clear()
      setUser(null)
      return null
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (tokens.access) loadMe()
    const onLogout = () => setUser(null)
    window.addEventListener('dorek:logout', onLogout)
    return () => window.removeEventListener('dorek:logout', onLogout)
  }, [loadMe])

  const login = async (email, password) => {
    const { data } = await api.post('/auth/login/', { email, password })
    tokens.set(data.access, data.refresh)
    setUser(data.user)
    // la langue de l'interface devient celle des e-mails
    if (data.user.language !== i18n.language) {
      api.patch('/auth/me/', { language: i18n.language }).catch(() => {})
    }
    return data.user
  }

  const logout = () => {
    tokens.clear()
    setUser(null)
  }

  const changeLanguage = (lang) => {
    i18n.changeLanguage(lang)
    if (user) api.patch('/auth/me/', { language: lang }).then(({ data }) => setUser(data)).catch(() => {})
  }

  return (
    <AuthContext.Provider value={{ user, setUser, loading, login, logout, loadMe, changeLanguage }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)

export function homeFor(user) {
  if (!user) return '/'
  return { CITIZEN: '/citizen', AGENT: '/agent', ADMIN: '/admin' }[user.role] || '/'
}
