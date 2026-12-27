import DietaryView from './DietaryView'
import { useAuth } from '../context/AuthContext'
import { useLocation } from '../context/LocationContext'

export default function SettingsView({ onNavigate, onLogout }) {
  const { user } = useAuth()
  const { location } = useLocation()
  const place = [location.locality, location.city].filter(Boolean).join(', ')

  return (
    <DietaryView title="Settings" subtitle="Your ordering preferences and account.">
      <section className="account-section">
        <h2>Delivery</h2>
        <p className="muted">{place ? `Delivering to ${place}.` : 'No delivery location set.'}</p>
        <div className="account-actions">
          <button className="link-btn" onClick={() => onNavigate('addresses')}>Manage saved addresses</button>
        </div>
      </section>

      <section className="account-section">
        <h2>Account</h2>
        <p className="muted">Signed in as {user?.email}</p>
        <div className="account-actions">
          <button className="link-btn" onClick={() => onNavigate('profile')}>Edit profile</button>
          <button className="link-btn" onClick={onLogout}>Log out</button>
        </div>
      </section>

      <div className="account-notice">
        <span className="account-tag">Coming soon</span>
        <p>Notifications, app language, password change and account deletion.</p>
      </div>
    </DietaryView>
  )
}
