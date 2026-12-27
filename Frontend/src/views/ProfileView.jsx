import { useCallback, useEffect, useState } from 'react'
import { getProfile, updateProfile } from '../services/profileService'
import CitySelect from '../components/ui/CitySelect'
import { useAuth } from '../context/AuthContext'
import { ALLERGENS, DIETS } from '../lib/diet'

const COMMON_ALLERGENS = ALLERGENS.map((a) => a.value)

// Profile view — reads/writes the existing /api/v1/profile contract.
// Diet and allergens here drive the backend guardrails for cart/orders.
export default function ProfileView({ onNavigate }) {
  const { user, refreshUser } = useAuth()
  const [form, setForm] = useState(null)
  const [allergenInput, setAllergenInput] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)

  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const p = await getProfile()
      setForm({
        full_name: p.full_name || user?.full_name || '',
        phone: p.phone || '',
        address: p.address || '',
        city: p.city || '',
        diet: p.diet || '',
        budget: p.budget != null ? String(p.budget) : '',
      })
      setAllergenInput((p.allergens || []).join(', '))
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [user])

  useEffect(() => { load() }, [load])

  function set(key, value) {
    setForm((f) => ({ ...f, [key]: value }))
    setSaved(false)
  }

  async function save(e) {
    e.preventDefault()
    setSaving(true); setError(''); setSaved(false)
    try {
      const body = {
        full_name: form.full_name || null,
        phone: form.phone || null,
        address: form.address || null,
        city: form.city || null,
        diet: form.diet || null,
        budget: form.budget === '' ? null : Number(form.budget),
        allergens: allergenInput.split(',').map((s) => s.trim().toLowerCase()).filter(Boolean),
      }
      await updateProfile(body)
      await refreshUser()
      setSaved(true)
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  if (loading) return <div className="muted">Loading profile…</div>
  if (!form) return <div className="panel-error">{error || 'Could not load profile.'}</div>

  return (
    <div className="profile-view">
      <header className="view-header">
        <h1>Profile</h1>
        <p className="muted">
          Diet and allergens are enforced on every cart and order.
          {' '}<button type="button" className="link-btn" onClick={() => onNavigate('dietary')}>Dietary preferences</button>
        </p>
      </header>

      <form className="profile-form" onSubmit={save}>
        <label>Full name
          <input value={form.full_name} onChange={(e) => set('full_name', e.target.value)} maxLength={120} />
        </label>
        <label>Phone
          <input value={form.phone} onChange={(e) => set('phone', e.target.value)} maxLength={20} />
        </label>
        <label>Address
          <input value={form.address} onChange={(e) => set('address', e.target.value)} maxLength={500} />
        </label>
        <label>City
          <CitySelect value={form.city} onChange={(v) => set('city', v)} />
        </label>
        <label>Diet
          <select value={form.diet} onChange={(e) => set('diet', e.target.value)}>
            {DIETS.map((d) => <option key={d.value} value={d.value}>{d.label}</option>)}
          </select>
        </label>
        <label>Budget per order (₹, blank = unlimited)
          <input type="number" min="0" step="1" value={form.budget} onChange={(e) => set('budget', e.target.value)} />
        </label>
        <label>Allergens (comma-separated)
          <input
            value={allergenInput}
            onChange={(e) => setAllergenInput(e.target.value)}
            placeholder="e.g. peanut, dairy"
            list="allergen-options"
          />
          <datalist id="allergen-options">
            {COMMON_ALLERGENS.map((a) => <option key={a} value={a} />)}
          </datalist>
          <span className="muted field-hint">Declared allergens are excluded from menus and blocked at checkout. This is not medical advice.</span>
        </label>

        {error && <div className="panel-error">{error}</div>}
        {saved && <div className="panel-success">Profile saved.</div>}
        <button className="btn-primary" disabled={saving}>{saving ? 'Saving…' : 'Save profile'}</button>
      </form>
    </div>
  )
}
