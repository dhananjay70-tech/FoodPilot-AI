import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { useAuth } from './AuthContext'
import { updateProfile } from '../services/profileService'
import { nearestCity } from '../services/locationService'

const LocationContext = createContext(null)

const EMPTY = { label: '', city: '', locality: '', lat: null, lon: null, source: null }

const fromCity = (city, lat, lon, source) => (city
  ? { label: city, city, locality: '', lat: lat ?? null, lon: lon ?? null, source }
  : EMPTY)

const num = (v) => (v == null ? null : Number(v))

// Why the browser could not give a position, by GeolocationPositionError code.
const GPS_ERRORS = {
  1: ['denied', 'Location permission denied. Allow location for this site, or choose your city below.'],
  2: ['unavailable', 'Your device could not determine its location. Choose your city below.'],
  3: ['timeout', 'Finding your location took too long. Try again or choose your city below.'],
}

// The delivery location: a city that has restaurants, saved on the profile.
// Position is only read when the user presses "Detect my current location".
export function LocationProvider({ children }) {
  const { user, refreshUser } = useAuth()
  const [location, setLocation] = useState(EMPTY)
  const [gps, setGps] = useState({ status: 'idle', error: '' })

  useEffect(() => {
    const p = user?.profile
    setLocation(fromCity(p?.city, num(p?.latitude), num(p?.longitude), 'profile'))
  }, [user])

  // Saves before showing it: rejects if the server did not accept the city.
  const apply = useCallback(async ({ city, lat = null, lon = null, source = 'manual' }) => {
    const saved = await updateProfile({ city, locality: null, latitude: lat, longitude: lon })
    setLocation(fromCity(saved.city, lat, lon, source))
    await refreshUser()
  }, [refreshUser])

  // Browser position -> nearest restaurant city. Resolves to
  // {city, distance_km, supported, lat, lon}, or null with gps.error set.
  const detect = useCallback(() => {
    const failed = (status, error) => { setGps({ status, error }); return null }
    if (!navigator.geolocation) {
      return Promise.resolve(failed('unavailable', 'This browser cannot share a location. Choose your city below.'))
    }
    setGps({ status: 'detecting', error: '' })
    return new Promise((resolve) => {
      navigator.geolocation.getCurrentPosition(
        async ({ coords }) => {
          try {
            const lat = Number(coords.latitude.toFixed(6))
            const lon = Number(coords.longitude.toFixed(6))
            const found = await nearestCity(lat, lon)
            setGps({ status: 'idle', error: '' })
            resolve({ ...found, lat, lon })
          } catch (e) {
            resolve(failed('error', e.message))
          }
        },
        (err) => resolve(failed(...(GPS_ERRORS[err?.code] || GPS_ERRORS[2]))),
        { enableHighAccuracy: false, timeout: 10000, maximumAge: 0 },
      )
    })
  }, [])

  const resetGps = useCallback(() => setGps({ status: 'idle', error: '' }), [])

  return (
    <LocationContext.Provider value={{ location, apply, gps, detect, resetGps }}>
      {children}
    </LocationContext.Provider>
  )
}

export function useLocation() {
  return useContext(LocationContext)
}
