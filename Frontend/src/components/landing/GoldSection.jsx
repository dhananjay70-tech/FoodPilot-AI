// The membership doesn't exist yet, so no prices or percentages are promised.
export default function GoldSection({ onSignIn }) {
  return (
    <section id="lp-offers" className="lx-band lx-gold" aria-labelledby="lx-gold-title">
      <div className="lx-wrap lx-center lx-reveal">
        <p className="lx-gold-kicker">A savings program for food lovers · Coming soon</p>
        <h2 id="lx-gold-title">★ Gold Benefits ★</h2>
        <div className="lx-gold-list">
          <div><span aria-hidden="true">🎟️</span><p><strong>Free Delivery</strong>Planned for members</p></div>
          <div><span aria-hidden="true">🛵</span><p><strong>Extra Savings</strong>Planned for members</p></div>
        </div>
        <button type="button" className="lx-btn lx-btn-light" onClick={onSignIn}>Sign in to view today's offers</button>
      </div>
      <svg className="lx-wave" viewBox="0 0 1440 120" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0 120C480 0 960 0 1440 120z" />
      </svg>
      <span className="lx-coin" aria-hidden="true">₹</span>
    </section>
  )
}
