import Icon from '../ui/Icon'
import { useCities } from './catalog'

// Zomato/Swiggy-style dark footer.
export default function LandingFooter() {
  const cities = useCities()

  return (
    <footer className="lp-footer">
      <div className="lp-footer-inner">
        <div className="lp-footer-brand">
          <div className="lp-footer-logo">
            <span className="lp-brand-mark"><Icon name="flame" size={18} strokeWidth={1.8} /></span>
            <span className="lp-brand-name">Food Pilot <em>AI</em></span>
          </div>
          <p>
            India's smartest AI-powered food discovery &amp; ordering marketplace.
            Faster cravings, better nutrition, and unbeatable local deals.
          </p>
        </div>
        <div className="lp-footer-col">
          <h4>Company</h4>
          <a href="#lp-top">About Us</a>
          <a href="#lp-ai">AI Concierge</a>
          <a href="#lp-offers">Offers &amp; Coupons</a>
          <a href="#lp-top">Careers</a>
        </div>
        <div className="lp-footer-col">
          <h4>Restaurant Cities</h4>
          {cities.map((c) => <a key={c} href="#lp-top">{c}</a>)}
        </div>
        <div className="lp-footer-col">
          <h4>Connect</h4>
          <div className="lp-socials">
            <a href="#lp-top" aria-label="Instagram"><Icon name="instagram" size={15} /></a>
            <a href="#lp-top" aria-label="Twitter"><Icon name="twitter" size={15} /></a>
            <a href="#lp-top" aria-label="LinkedIn"><Icon name="linkedin" size={15} /></a>
          </div>
        </div>
      </div>
      <div className="lp-footer-copy">© 2026 Food Pilot AI Technologies Pvt. Ltd. All rights reserved.</div>
    </footer>
  )
}
