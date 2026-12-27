import { useCallback, useEffect, useRef, useState } from 'react'
import Icon from '../ui/Icon'
import AgentStatus from './AgentStatus'
import LocationPicker from '../layout/LocationPicker'
import { useAuth } from '../../context/AuthContext'
import { useCart } from '../../context/CartContext'
import { useLocation } from '../../context/LocationContext'

export default function AgentHeader({
  status, voice, canReset, onReset, cartOpen, onToggleCart, onMenu, onClose, onNavigate,
}) {
  const { user, logout } = useAuth()
  const { cart } = useCart()
  const { location } = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)
  const [pickerOpen, setPickerOpen] = useState(false)
  const closePicker = useCallback(() => setPickerOpen(false), [])
  const menuRef = useRef(null)
  const name = user?.profile?.full_name || user?.email?.split('@')[0] || 'You'
  const count = cart.item_count || 0

  useEffect(() => {
    if (!menuOpen) return
    const close = (e) => { if (!menuRef.current?.contains(e.target)) setMenuOpen(false) }
    document.addEventListener('click', close)
    return () => document.removeEventListener('click', close)
  }, [menuOpen])

  const go = (view) => { setMenuOpen(false); onNavigate(view) }

  return (
    <header className="agh">
      {onClose ? (
        <button className="agh-btn" onClick={onClose} aria-label="Close assistant"><Icon name="arrowLeft" size={18} /></button>
      ) : (
        <button className="agh-btn agh-menu" onClick={onMenu} aria-label="Open menu"><Icon name="menu" size={18} /></button>
      )}
      <span className="agh-mark" aria-hidden><Icon name="sparkles" size={16} /></span>
      <div className="agh-title">
        <h1>FoodPilot <em>AI</em></h1>
        <AgentStatus status={status} />
      </div>
      <div className="agh-actions">
        <button className="agh-btn agh-loc" onClick={() => setPickerOpen(true)} aria-label="Change delivery location">
          <Icon name="mapPin" size={16} />
          <span>{location.locality || location.city || user?.profile?.city || 'Set location'}</span>
        </button>
        <button className="agh-btn" onClick={onReset} disabled={!canReset} title="Start a new conversation">
          <Icon name="edit" size={16} />
          <span>New chat</span>
        </button>
        <button
          className={`agh-btn ${voice.voiceOn ? 'is-on' : ''}`}
          onClick={() => voice.setVoiceOn(!voice.voiceOn)}
          aria-pressed={voice.voiceOn}
          aria-label="Spoken replies in voice mode"
          title={voice.voiceOn ? 'Mute voice mode replies' : 'Speak replies in voice mode'}
        >
          <Icon name={voice.voiceOn ? 'volume' : 'mute'} size={16} />
        </button>
        <button
          className={`agh-btn agh-cart ${cartOpen ? 'is-on' : ''}`}
          onClick={onToggleCart}
          aria-expanded={cartOpen}
          aria-label={`Cart, ${count} item${count === 1 ? '' : 's'}`}
        >
          <Icon name="basket" size={17} />
          {count > 0 && <b key={count}>{count}</b>}
        </button>
        <div className="agh-profile" ref={menuRef}>
          <button className="agh-avatar" onClick={() => setMenuOpen((v) => !v)} aria-expanded={menuOpen} aria-label="Account menu">
            {(name[0] || 'U').toUpperCase()}
          </button>
          {menuOpen && (
            <div className="agh-menu-drop">
              <div className="agh-menu-user"><strong>{name}</strong><span>{user?.email}</span></div>
              <button onClick={() => go('profile')}><Icon name="user" size={14} /> Profile</button>
              <button onClick={() => go('orders')}><Icon name="box" size={14} /> My orders</button>
              <button onClick={logout}><Icon name="logout" size={14} /> Log out</button>
            </div>
          )}
        </div>
      </div>
      <LocationPicker open={pickerOpen} onClose={closePicker} />
    </header>
  )
}
