import { useCallback, useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { getProfile, updateProfile } from '../services/profileService'
import { ALLERGENS, DIETS } from '../lib/diet'

const canonical = (value) => value.trim().toLowerCase().replace(/[\s-]+/g, '_')

// Diet, allergens and budget from the profile; the server enforces them on
// menus, the cart and every order.
export default function DietaryView({
  title = 'Dietary preferences',
  subtitle = 'Applied to menus, your cart, orders and the AI Agent.',
  children,
}) {
  const { refreshUser } = useAuth()
  const [form, setForm] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)

  const load = useCallback(async () => {
    setError('')
    try {
      const p = await getProfile()
      setForm({
        diet: p.diet || '',
        allergens: (p.allergens || []).map(canonical),
        budget: p.budget != null ? String(Number(p.budget)) : '',
      })
    } catch (e) {
      setError(e.message)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const set = (patch) => { setForm((f) => ({ ...f, ...patch })); setSaved(false) }

  async function save(e) {
    e.preventDefault()
    setBusy(true); setError(''); setSaved(false)
    try {
      await updateProfile({
        diet: form.diet || null,
        allergens: form.allergens,
        budget: form.budget === '' ? null : Number(form.budget),
      })
      await refreshUser()
      setSaved(true)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  // keep tags saved earlier that are not in the standard list
  const extra = (form?.allergens || []).filter((a) => !ALLERGENS.some((x) => x.value === a))

  return (
    <div className="account-view">
      <header className="view-header">
        <h1>{title}</h1>
        <p className="muted">{subtitle}</p>
      </header>

      {error && <div className="panel-error">{error}</div>}
      {!form && !error && <div className="muted">Loading preferences…</div>}
      {!form && error && <button className="btn-ghost" onClick={load}>Try again</button>}

      {form && (
        <form className="profile-form" onSubmit={save}>
          <fieldset className="diet-group">
            <legend>Diet</legend>
            {DIETS.map((d) => (
              <label key={d.value} className={`diet-chip ${form.diet === d.value ? 'is-on' : ''}`}>
                <input type="radio" name="diet" checked={form.diet === d.value} onChange={() => set({ diet: d.value })} />
                <span><strong>{d.label}</strong><small>{d.hint}</small></span>
              </label>
            ))}
          </fieldset>
          <fieldset className="diet-group">
            <legend>Avoid these allergens</legend>
            {[...ALLERGENS, ...extra.map((a) => ({ value: a, label: `${a} (matches no dish)` }))].map((a) => {
              const on = form.allergens.includes(a.value)
              return (
                <label key={a.value} className={`diet-chip ${on ? 'is-on' : ''}`}>
                  <input
                    type="checkbox"
                    checked={on}
                    onChange={() => set({ allergens: on ? form.allergens.filter((x) => x !== a.value) : [...form.allergens, a.value] })}
                  />
                  <span><strong>{a.label}</strong></span>
                </label>
              )
            })}
          </fieldset>
          <p className="muted field-hint">Based on the allergens each dish declares. This is not medical advice.</p>
          <label>Budget per order (₹, blank = no limit)
            <input type="number" min="0" step="1" value={form.budget} onChange={(e) => set({ budget: e.target.value })} />
          </label>
          {saved && <div className="panel-success">Preferences saved.</div>}
          <button className="btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save preferences'}</button>
        </form>
      )}
      {children}
    </div>
  )
}
