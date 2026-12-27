import { ORDER_STEPS, STATUS_LABEL } from '../../lib/format'

// Progress from the order's real status; nothing is advanced on a timer.
export default function OrderTimeline({ status }) {
  const at = ORDER_STEPS.indexOf(status)
  if (at < 0) return null
  return (
    <ol className="order-timeline" aria-label={`Order status: ${STATUS_LABEL[status]}`}>
      {ORDER_STEPS.map((s, i) => (
        <li key={s} className={i < at ? 'is-done' : i === at ? 'is-current' : ''} aria-current={i === at ? 'step' : undefined}>
          <i />
          <span>{STATUS_LABEL[s]}</span>
        </li>
      ))}
    </ol>
  )
}
