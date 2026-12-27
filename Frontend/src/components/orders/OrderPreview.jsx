import Icon from '../ui/Icon'
import { inr } from '../../lib/format'

// Order confirmation card shown when the agent returns
// requires_confirmation. The user must click explicitly — an LLM tool call
// is never treated as approval. `preview` is the server's own summary that
// the confirmation is bound to; `step` is 2 for the high-value second approval.
export default function OrderPreview({ busy, preview, step = 1, onConfirm, onDismiss }) {
  const twoStep = step === 2 || preview?.requires_second_confirmation
  return (
    <section className="order-card-ui order-preview-ui" aria-label="Order confirmation">
      <header className="ocu-head">
        <span className="ocu-badge"><Icon name="receipt" size={16} /></span>
        <div>
          <strong>{step === 2 ? 'Confirm once more' : 'Review your order'}</strong>
          <span>{step === 2 ? 'Orders above ₹2,000 need a second approval.' : 'Nothing is ordered until you confirm.'}</span>
        </div>
        {twoStep && <span className="ocu-step">Step {step} of 2</span>}
      </header>

      {preview ? (
        <>
          <ul className="ocu-lines">
            {preview.items.map((item, i) => (
              <li key={i}>
                <span className="ocu-qty">{item.quantity}×</span>
                <span className="ocu-name">
                  {item.name}
                  {item.restaurant_name && <small>{item.restaurant_name}</small>}
                </span>
                <span>{inr(item.line_total)}</span>
              </li>
            ))}
          </ul>
          <dl className="ocu-totals">
            <div><dt>Subtotal</dt><dd>{inr(preview.items_subtotal)}</dd></div>
            <div><dt>Delivery fee</dt><dd>{inr(preview.delivery_fee)}</dd></div>
            {Number(preview.discount_amount) > 0 && <div><dt>Discount ({preview.coupon_code})</dt><dd>−{inr(preview.discount_amount)}</dd></div>}
            <div className="ocu-grand"><dt>Total</dt><dd>{inr(preview.grand_total)}</dd></div>
          </dl>
          <p className="ocu-note"><Icon name="lock" size={12} /> Cash on Delivery{preview.expires_at && ` · valid until ${new Date(preview.expires_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`}</p>
        </>
      ) : (
        <p className="ocu-note">Check the summary in the message above before confirming.</p>
      )}

      <div className="ocu-actions">
        <button className="btn-ghost" onClick={onDismiss} disabled={busy}>Go back</button>
        <button className="btn-primary" onClick={onConfirm} disabled={busy}>
          {busy ? 'Please wait…' : preview ? `Confirm order · ${inr(preview.grand_total)}` : 'Confirm order'}
        </button>
      </div>
    </section>
  )
}
