import { useCities, useTotals } from './catalog'

export default function StatsBar() {
  const totals = useTotals()
  const cities = useCities()
  const show = (n) => (n ? n.toLocaleString('en-IN') : '—')
  const stats = [
    [show(totals?.restaurants), 'restaurants', '🏪'],
    [show(cities.length), 'cities', '📍'],
    [show(totals?.dishes), 'dishes on the menu', '🍽️'],
  ]

  return (
    <section className="lx-band lx-stats" aria-labelledby="lx-stats-title">
      <svg className="lx-lines" viewBox="0 0 1440 600" fill="none" preserveAspectRatio="none" aria-hidden="true">
        <path d="M-80 120C120 40 260 280 180 420 110 540-40 520-100 460" />
        <path d="M1520 80C1320 20 1140 240 1260 400 1360 530 1480 460 1560 390" />
      </svg>
      <div className="lx-wrap lx-center lx-reveal">
        <h2 id="lx-stats-title" className="lx-big">Better food for<br />more people</h2>
        <p>Discover new tastes from restaurants in your city, delivered to your doorstep.</p>
        <dl>
          {stats.map(([value, label, icon]) => (
            <div key={label}>
              <span aria-hidden="true">{icon}</span>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  )
}
