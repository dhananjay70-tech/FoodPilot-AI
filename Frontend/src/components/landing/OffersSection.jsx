import Icon from '../ui/Icon'

// Coupons belong to an account and the server only returns them to a signed-in
// user, so this page lists none of its own.
export default function OffersSection({ onSignIn }) {
  return (
    <section id="lp-offers" className="lx-section" aria-labelledby="lx-offers-title">
      <div className="lx-offer">
        <span className="lx-offer-icon"><Icon name="badgePercent" size={28} /></span>
        <div>
          <h2 id="lx-offers-title">Offers &amp; Rewards</h2>
          <p>Sign in to see the coupons currently available to your account.</p>
        </div>
        <button type="button" className="lx-btn lx-btn-light" onClick={onSignIn}>Sign in to view offers</button>
      </div>
    </section>
  )
}
