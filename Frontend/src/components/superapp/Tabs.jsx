import Icon from '../ui/Icon'
import { SA_PLANNER_OPTIONS } from '../../data/mockSuperApp'

const inr = (v) => `₹${v}`

// ---------- My Orders ----------
export function OrdersTab({ orders, onRate, onReorder }) {
  return (
    <div className="sa-tab">
      <div className="sa-tab-head">
        <h1>My Orders &amp; Reorder</h1>
        <p>Rate your past meals or reorder everything directly into your cart.</p>
      </div>
      <div className="sa-orders-grid">
        {orders.map((o, idx) => (
          <div key={o.id} className="sa-card sa-order">
            <div className="sa-order-top">
              <div>
                <p className="sa-order-rest">{o.restaurant}</p>
                <p className="sa-order-id">{o.id} • {o.date}</p>
              </div>
              <span className={`sa-status ${o.status === 'Delivered' ? 'delivered' : 'live'}`}>{o.status}</span>
            </div>
            <p className="sa-order-item">{o.item} • <span className="sa-muted-sm">{inr(o.total)}</span></p>
            <div className="sa-order-foot">
              <div className="sa-stars">
                {[1, 2, 3, 4, 5].map((s) => (
                  <button
                    key={s}
                    className={s <= o.rating ? 'on' : ''}
                    onClick={() => onRate(idx, s)}
                    aria-label={`Rate ${s} stars`}
                  >★</button>
                ))}
              </div>
              <button className="sa-reorder" onClick={() => onReorder(o.restId)}>Reorder to Cart</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

// ---------- AI Meal Planner ----------
export function PlannerTab({ planIdx, onRegenerate, onAdd }) {
  const plan = SA_PLANNER_OPTIONS[planIdx % SA_PLANNER_OPTIONS.length]
  const kcal = plan.reduce((s, x) => s + x.kcal, 0)
  const pro = plan.reduce((s, x) => s + x.pro, 0)
  const cost = plan.reduce((s, x) => s + x.cost, 0)
  return (
    <div className="sa-tab">
      <div className="sa-card sa-planner-head">
        <div>
          <h1>AI Daily Meal Planner</h1>
          <p>Smartly balanced for calories, protein &amp; your daily budget.</p>
        </div>
        <button className="sa-primary-btn" onClick={onRegenerate}>
          <Icon name="refreshCw" size={14} /> Regenerate with AI
        </button>
      </div>
      <div className="sa-planner-summary">
        <div className="sa-card sa-stat"><p>Calories</p><strong>{kcal} kcal</strong></div>
        <div className="sa-card sa-stat"><p>Total Protein</p><strong className="sa-green">{pro}g</strong></div>
        <div className="sa-card sa-stat"><p>Est. Budget</p><strong className="sa-orange">{inr(cost)}</strong></div>
      </div>
      <div className="sa-planner-grid">
        {plan.map((m, i) => (
          <div key={i} className="sa-card sa-plan-meal">
            <div>
              <span className="sa-plan-slot">{m.slot}</span>
              <h3>{m.name}</h3>
              <p className="sa-muted-sm">{m.kcal} kcal • <b className="sa-green">{m.pro}g protein</b></p>
            </div>
            <div className="sa-plan-foot">
              <strong>{inr(m.cost)}</strong>
              <button className="sa-add-btn sa-add-dark" onClick={() => onAdd(m)}>Add</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

// ---------- Saved ----------
export function SavedTab({ saved, onOpen, onToggleWish }) {
  return (
    <div className="sa-tab">
      <div className="sa-tab-head">
        <h1>Saved &amp; Collections</h1>
        <p>Your wishlisted restaurants and favorite go-to meals.</p>
      </div>
      {saved.length === 0 ? (
        <p className="sa-muted-sm">No saved restaurants yet. Tap the heart icon on any card!</p>
      ) : (
        <div className="sa-rest-grid">
          {saved.map((r) => (
            <div key={r.id} className="sa-card sa-saved" onClick={() => onOpen(r.id)}>
              <img src={r.img} alt={r.name} />
              <div className="sa-saved-info">
                <div>
                  <p className="sa-saved-name">{r.name}</p>
                  <p className="sa-muted-sm">{r.rating} ★ • {r.time} mins</p>
                </div>
                <button
                  className="sa-wish-static"
                  onClick={(e) => { e.stopPropagation(); onToggleWish(r.id) }}
                  aria-label="Remove from saved"
                >
                  <Icon name="heart" size={15} className="sa-heart-on" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ---------- Insights (SVG charts — no chart.js dependency) ----------
const SPEND = [5800, 6200, 5400, 5120]
const BUDGET = 7000
const MONTHS = ['Sep', 'Oct', 'Nov', 'Dec']
const MACROS = [
  { label: 'Protein', pct: 34, color: '#10B981' },
  { label: 'Carbs', pct: 44, color: '#FC8019' },
  { label: 'Fats', pct: 22, color: '#E23744' },
]

function SpendChart() {
  const w = 560, h = 220, pad = 30
  const max = 8000
  const bw = (w - pad * 2) / SPEND.length
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="sa-chart">
      {[0, 2000, 4000, 6000, 8000].map((v) => {
        const y = h - pad - (v / max) * (h - pad * 2)
        return (
          <g key={v}>
            <line x1={pad} x2={w - pad} y1={y} y2={y} stroke="#e7e5e4" strokeWidth="1" />
            <text x={pad - 6} y={y + 3} textAnchor="end" fontSize="9" fill="#a8a29e">₹{v / 1000}k</text>
          </g>
        )
      })}
      {SPEND.map((v, i) => {
        const x = pad + i * bw + bw * 0.18
        const bh = (v / max) * (h - pad * 2)
        return <rect key={i} x={x} y={h - pad - bh} width={bw * 0.64} height={bh} rx="7" fill="#FC8019" />
      })}
      {/* budget line */}
      {(() => {
        const y = h - pad - (BUDGET / max) * (h - pad * 2)
        return <line x1={pad} x2={w - pad} y1={y} y2={y} stroke="#10B981" strokeWidth="2.5" strokeDasharray="7 5" />
      })()}
      {MONTHS.map((m, i) => (
        <text key={m} x={pad + i * bw + bw / 2} y={h - 8} textAnchor="middle" fontSize="10" fontWeight="700" fill="#78716c">{m}</text>
      ))}
    </svg>
  )
}

function MacroDonut() {
  const r = 62, cx = 100, cy = 100, c = 2 * Math.PI * r
  let acc = 0
  return (
    <svg viewBox="0 0 200 200" className="sa-donut">
      <circle cx={cx} cy={cy} r={r} fill="none" stroke="#f1f0ee" strokeWidth="26" />
      {MACROS.map((m) => {
        const frac = m.pct / 100
        const el = (
          <circle
            key={m.label}
            cx={cx} cy={cy} r={r} fill="none"
            stroke={m.color} strokeWidth="26"
            strokeDasharray={`${frac * c} ${c}`}
            strokeDashoffset={-acc * c}
            transform={`rotate(-90 ${cx} ${cy})`}
          />
        )
        acc += frac
        return el
      })}
      <text x={cx} y={cy - 4} textAnchor="middle" fontSize="20" fontWeight="800" fill="#1C1C1C">1,840</text>
      <text x={cx} y={cy + 14} textAnchor="middle" fontSize="10" fontWeight="700" fill="#78716c">kcal avg</text>
      <g fontSize="10" fontWeight="700">
        {MACROS.map((m, i) => (
          <g key={m.label} transform={`translate(150, ${62 + i * 22})`}>
            <rect width="10" height="10" rx="3" fill={m.color} />
            <text x="15" y="9" fill="#44403c">{m.label} {m.pct}%</text>
          </g>
        ))}
      </g>
    </svg>
  )
}

export function InsightsTab({ ordersCount }) {
  return (
    <div className="sa-tab">
      <div className="sa-tab-head">
        <h1>Spend &amp; Nutrition Insights</h1>
        <p>Your monthly food savings, orders, and daily macro balance.</p>
      </div>
      <div className="sa-stats3">
        <div className="sa-card sa-stat-big"><p>Total Saved via AI Coupons</p><strong className="sa-green">₹1,840</strong><small className="sa-green">Top 4% saver in Gurugram</small></div>
        <div className="sa-card sa-stat-big"><p>Orders This Month</p><strong>{ordersCount}</strong><small>Avg delivery time: 21 mins</small></div>
        <div className="sa-card sa-stat-big"><p>Avg Protein / Day</p><strong className="sa-orange">102g</strong><small className="sa-green">92% of daily target</small></div>
      </div>
      <div className="sa-charts">
        <div className="sa-card sa-chart-card">
          <h3>Monthly Food Spend vs Budget (₹)</h3>
          <SpendChart />
        </div>
        <div className="sa-card sa-chart-card">
          <h3>Macro &amp; Category Mix</h3>
          <MacroDonut />
        </div>
      </div>
    </div>
  )
}
