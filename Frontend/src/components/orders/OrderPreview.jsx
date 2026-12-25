// Order confirmation card shown when the agent returns
// requires_confirmation. The user must click explicitly — an LLM tool call
// is never treated as approval. High-value orders simply surface this card
// again after the first confirmation attempt (backend enforces the second
// ack); the UI labels that case honestly.
export default function OrderPreview({ busy, onConfirm, onDismiss }) {
  return (
    <div className="order-preview">
      <div className="order-preview-title">Ready to place your order?</div>
      <div className="order-preview-hint">
        Review the preview in the message above, then confirm explicitly.
        Large orders may ask for one more confirmation.
      </div>
      <div className="order-preview-actions">
        <button className="btn-primary" onClick={onConfirm} disabled={busy}>
          {busy ? 'Placing…' : 'Confirm order'}
        </button>
        <button className="btn-ghost" onClick={onDismiss} disabled={busy}>
          Go back
        </button>
      </div>
    </div>
  )
}
