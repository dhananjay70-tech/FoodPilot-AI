import { useCallback, useEffect, useState } from 'react'
import Icon from '../components/ui/Icon'
import CitySelect from '../components/ui/CitySelect'
import { useAuth } from '../context/AuthContext'
import {
  createAddress, deleteAddress, listAddresses, setDefaultAddress, updateAddress,
} from '../services/accountService'

const BLANK = { label: 'Home', address_line: '', locality: '', city: '' }

export default function AddressesView() {
  const { user, refreshUser } = useAuth()
  const [addresses, setAddresses] = useState(null)
  const [form, setForm] = useState(null) // { id?, label, address_line, locality, city }
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    setError('')
    try { setAddresses(await listAddresses()) } catch (e) { setError(e.message) }
  }, [])

  useEffect(() => { load() }, [load])

  // every change can move the default, which the profile mirrors
  async function change(action) {
    setBusy(true); setError('')
    try {
      await action()
      setForm(null)
      await load()
      await refreshUser()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  function submit(e) {
    e.preventDefault()
    const { id, label, address_line, locality, city } = form
    const body = { label, address_line, locality: locality || null, city }
    change(() => (id ? updateAddress(id, body) : createAddress(body)))
  }

  function startNew() {
    const profile = user?.profile || {}
    // offer the address already on the profile as the first saved one
    setForm(addresses?.length ? { ...BLANK } : {
      ...BLANK, address_line: profile.address || '', locality: profile.locality || '', city: profile.city || '',
    })
  }

  const field = (key, label, extra) => (
    <label>{label}
      <input value={form[key] || ''} onChange={(e) => setForm({ ...form, [key]: e.target.value })} {...extra} />
    </label>
  )

  return (
    <div className="account-view">
      <header className="view-header">
        <h1>Saved addresses</h1>
        <p className="muted">The default address is used at checkout and to find restaurants.</p>
      </header>

      {error && <div className="panel-error">{error}</div>}
      {addresses === null && !error && <div className="muted">Loading addresses…</div>}
      {addresses === null && error && <button className="btn-ghost" onClick={load}>Try again</button>}
      {addresses?.length === 0 && !form && (
        <div className="cart-empty"><p className="muted">No saved addresses yet.</p></div>
      )}

      <ul className="account-list">
        {addresses?.map((a) => (
          <li key={a.id} className={`account-card ${a.is_default ? 'is-default' : ''}`}>
            <span className="account-icon"><Icon name="mapPin" size={17} /></span>
            <div className="account-card-body">
              <strong>{a.label} {a.is_default && <span className="account-tag">Default</span>}</strong>
              <span>{a.address_line}</span>
              <span className="muted">{[a.locality, a.city].filter(Boolean).join(', ')}</span>
              <div className="account-actions">
                {!a.is_default && <button className="link-btn" disabled={busy} onClick={() => change(() => setDefaultAddress(a.id))}>Deliver here</button>}
                <button className="link-btn" disabled={busy} onClick={() => setForm({ ...a })}>Edit</button>
                <button
                  className="link-btn"
                  disabled={busy}
                  onClick={() => { if (window.confirm(`Delete the address “${a.label}”?`)) change(() => deleteAddress(a.id)) }}
                >
                  Delete
                </button>
              </div>
            </div>
          </li>
        ))}
      </ul>

      {form ? (
        <form className="profile-form" onSubmit={submit}>
          {field('label', 'Label', { required: true, maxLength: 40, placeholder: 'Home, Work…' })}
          {field('address_line', 'Address', { required: true, maxLength: 500, placeholder: 'Flat, building, street, landmark' })}
          {field('locality', 'Locality (optional)', { maxLength: 120 })}
          <label>City
            <CitySelect required value={form.city || ''} onChange={(city) => setForm({ ...form, city })} />
          </label>
          <div className="account-actions">
            <button className="btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save address'}</button>
            <button type="button" className="btn-ghost" onClick={() => setForm(null)}>Cancel</button>
          </div>
        </form>
      ) : (
        addresses && <button className="btn-primary" onClick={startNew}>Add address</button>
      )}
    </div>
  )
}
