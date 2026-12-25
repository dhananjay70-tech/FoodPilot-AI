import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { configureApi } from '../services/api'
import { getMe } from '../services/profileService'

const AuthContext = createContext(null)
const TOKEN_KEY = 'fp_token'

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY) || '')
  const [user, setUser] = useState(null)

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY)
    setToken('')
    setUser(null)
  }, [])

  const signIn = useCallback((accessToken) => {
    localStorage.setItem(TOKEN_KEY, accessToken)
    setToken(accessToken)
  }, [])

  useEffect(() => {
    configureApi({
      tokenGetter: () => localStorage.getItem(TOKEN_KEY) || '',
      unauthorizedHandler: logout,
    })
  }, [logout])

  useEffect(() => {
    if (!token) { setUser(null); return }
    let alive = true
    getMe()
      .then((me) => { if (alive) setUser(me) })
      .catch(() => { if (alive) logout() })
    return () => { alive = false }
  }, [token, logout])

  return (
    <AuthContext.Provider value={{ token, user, signIn, logout, ready: !!token && !!user }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
