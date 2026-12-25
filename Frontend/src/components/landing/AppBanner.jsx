import Icon from '../ui/Icon'
import { APP_PREVIEW_IMAGE } from '../../data/mockMenu'

// Mobile app banner — static marketing section with phone mock.
export default function AppBanner({ onToast }) {
  return (
    <section className="lp-section lp-appbanner">
      <div className="lp-appbanner-card">
        <div className="lp-appbanner-text">
          <span className="lp-eyebrow">Get the Experience</span>
          <h2>Get the <span>Food Pilot AI</span> App</h2>
          <p>
            Enjoy faster voice ordering, real-time GPS tracking, exclusive app-only
            coupon drops, and personalized daily meal plans in your pocket.
          </p>
          <div className="lp-store-btns">
            <button className="lp-store-btn" onClick={() => onToast('Google Play link sent! Check your device.')}>
              <Icon name="play" size={18} className="lp-store-play" />
              <span className="lp-store-btn-text">
                <small>GET IT ON</small>
                <strong>Google Play</strong>
              </span>
            </button>
            <button className="lp-store-btn" onClick={() => onToast('App Store link sent! Check your device.')}>
              <Icon name="smartphone" size={18} />
              <span className="lp-store-btn-text">
                <small>Download on the</small>
                <strong>App Store</strong>
              </span>
            </button>
          </div>
        </div>
        <div className="lp-phone">
          <div className="lp-phone-screen">
            <div className="lp-phone-notch" />
            <div className="lp-phone-body">
              <div className="lp-phone-head">
                <span>Food Pilot AI</span>
                <span className="lp-phone-live">LIVE</span>
              </div>
              <div className="lp-phone-card">
                <p className="lp-phone-match">98% AI Match</p>
                <p className="lp-phone-dish">Hyderabadi Dum Biryani</p>
                <p className="lp-phone-meta">₹249 • Arriving in 22 mins</p>
              </div>
              <img src={APP_PREVIEW_IMAGE} alt="App preview" />
              <div className="lp-phone-cta">Track Live Order →</div>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
