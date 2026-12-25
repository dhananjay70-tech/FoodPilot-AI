import Icon from '../ui/Icon'

const STEPS = [
  { label: 'Order received by kitchen', state: 'done' },
  { label: 'Chef is preparing your fresh meal', state: 'active' },
  { label: 'Rider on the way to your location', state: 'todo' },
]

// Simulated order-confirmed modal (pf4 demo flow).
export default function TrackingModal({ open, orderId, onClose }) {
  if (!open) return null
  return (
    <div className="lp-modal-backdrop" onClick={onClose}>
      <div className="lp-modal" onClick={(e) => e.stopPropagation()}>
        <div className="lp-modal-badge"><Icon name="checkCircle" size={34} /></div>
        <h3>Order Confirmed!</h3>
        <p className="lp-modal-sub">Order #FP-{orderId} • Arriving in <strong>24 mins</strong></p>
        <div className="lp-track">
          {STEPS.map((s) => (
            <div key={s.label} className={`lp-track-step ${s.state}`}>
              <span className="lp-track-dot" />
              {s.label}
            </div>
          ))}
        </div>
        <button className="lp-modal-btn" onClick={onClose}>Back to Exploring</button>
      </div>
    </div>
  )
}
