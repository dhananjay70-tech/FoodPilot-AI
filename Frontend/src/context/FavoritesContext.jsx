import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { useAuth } from './AuthContext'
import { listFavorites, removeFavorite, saveFavorite } from '../services/accountService'

const FavoritesContext = createContext(null)
const EMPTY = { restaurants: [], dishes: [] }

// The signed-in user's saved restaurants and dishes, shared by every heart
// button. A heart only changes once the server has confirmed it.
export function FavoritesProvider({ children }) {
  const { token } = useAuth()
  const [favorites, setFavorites] = useState(EMPTY)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const session = useRef(token)
  session.current = token

  const refresh = useCallback(async () => {
    if (!token) { setFavorites(EMPTY); return }
    setLoading(true); setError('')
    try {
      const data = await listFavorites()
      if (session.current === token) setFavorites(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => { setFavorites(EMPTY); refresh() }, [refresh])

  const isSaved = useCallback(
    (kind, id) => favorites[kind].some((x) => x.id === id), [favorites])

  const toggle = useCallback(async (kind, id) => {
    const saved = favorites[kind].some((x) => x.id === id)
    await (saved ? removeFavorite : saveFavorite)(kind, id)
    await refresh()
  }, [favorites, refresh])

  return (
    <FavoritesContext.Provider value={{ favorites, loading, error, refresh, isSaved, toggle }}>
      {children}
    </FavoritesContext.Provider>
  )
}

export function useFavorites() {
  return useContext(FavoritesContext)
}
