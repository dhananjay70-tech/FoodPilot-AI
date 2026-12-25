import Icon from '../ui/Icon'

const OFFERS = [
  {
    tag: 'Most Popular',
    title: '50% OFF up to ₹100',
    code: 'PILOT50',
    sub: 'Min ₹199',
    gradient: 'lp-offer-orange',
    icon: 'copy',
  },
  {
    tag: 'AI Exclusive',
    title: 'FREE DELIVERY',
    code: null,
    sub: 'On all AI Picks above ₹299',
    gradient: 'lp-offer-green',
    icon: 'bike',
  },
  {
    tag: 'Healthy Bowls',
    title: 'Flat ₹120 OFF on Bowls',
    code: 'FIT120',
    sub: 'Min ₹349',
    gradient: 'lp-offer-dark',
    icon: 'copy',
  },
]

// Top offers strip — coupon cards copy their code to the clipboard.
export default function OffersSection({ onCopy }) {
  return (
    <section id="lp-offers" className="lp-section lp-offers">
      <div className="lp-section-head">
        <h2><Icon name="badgePercent" size={22} className="lp-offer-icon" /> Top Offers for You</h2>
        <span className="lp-offers-hint">Tap any coupon to copy</span>
      </div>
      <div className="lp-offers-grid">
        {OFFERS.map((o) => (
          <button
            key={o.title}
            className={`lp-offer ${o.gradient}`}
            onClick={() => onCopy(o.code || o.title)}
          >
            <span className="lp-offer-tag">{o.tag}</span>
            <h3>{o.title}</h3>
            <p>
              {o.code
                ? <>Use code <strong>{o.code}</strong> • {o.sub}</>
                : o.sub}
            </p>
            <span className="lp-offer-iconbox"><Icon name={o.icon} size={18} /></span>
          </button>
        ))}
      </div>
    </section>
  )
}
