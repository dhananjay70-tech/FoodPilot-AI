import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { useAuth } from './AuthContext'
import { updateProfile } from '../services/profileService'

const LocationContext = createContext(null)

const EMPTY = { label: '', city: '', locality: '', lat: null, lon: null }

const fromCity = (city, lat, lon) => (city
  ? { label: city, city, locality: '', lat: lat ?? null, lon: lon ?? null }
  : EMPTY)

const num = (v) => (v == null ? null : Number(v))

// The delivery location: a city that has restaurants, saved on the profile.
export function LocationProvider({ children }) {
  const { user, refreshUser } = useAuth()
  const [location, setLocation] = useState(EMPTY)

  useEffect(() => {
    const p = user?.profile
    setLocation(fromCity(p?.city, num(p?.latitude), num(p?.longitude)))
  }, [user])

  // Saves before showing it: rejects if the server did not accept the city.
  const apply = useCallback(async (city) => {
    const saved = await updateProfile({ city, locality: null, latitude: null, longitude: null })
    setLocation(fromCity(saved.city))
    await refreshUser()
  }, [refreshUser])

  return (
    <LocationContext.Provider value={{ location, apply }}>
      {children}
    </LocationContext.Provider>
  )
}

export function useLocation() {
  return useContext(LocationContext)
}
