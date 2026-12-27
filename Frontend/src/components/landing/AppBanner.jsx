import StoreBadges from './StoreBadges'

export default function AppBanner({ onToast }) {
  return (
    <section className="lx-band" aria-labelledby="lx-app-title">
      <div className="lx-wrap lx-reveal">
        <div className="lx-app">
          <div className="lx-app-copy">
            <h2 id="lx-app-title">Get the app, soon!</h2>
            <p>The mobile app isn't available yet. Everything works in your phone's browser today.</p>
            <StoreBadges onToast={onToast} />
          </div>
          <div className="lx-phone lx-phone-small" aria-hidden="true">
            <i />
            <p>FoodPilot app<br />coming soon</p>
            <span>📱</span>
          </div>
        </div>
      </div>
    </section>
  )
}
