import { useState } from 'react'
import Icon from './Icon'
import { useFavorites } from '../../context/FavoritesContext'

export default function FavoriteButton({ kind, id, name }) {
  const { isSaved, toggle } = useFavorites()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const saved = isSaved(kind, id)
  const label = saved ? `Remove ${name} from favorites` : `Save ${name} to favorites`

  async function onClick(e) {
    e.stopPropagation()
    setBusy(true); setError('')
    try {
      await toggle(kind, id)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <button
      type="button"
      className={`fav-btn ${saved ? 'is-saved' : ''} ${error ? 'has-error' : ''}`}
      onClick={onClick}
      disabled={busy}
      aria-pressed={saved}
      aria-label={label}
      title={error || label}
    >
      <Icon name="heart" size={16} />
    </button>
  )
}
