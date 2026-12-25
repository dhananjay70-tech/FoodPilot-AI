import Icon from '../ui/Icon'

// Bottom toast notification (replaces alert()).
export default function Toast({ toast }) {
  if (!toast) return null
  return (
    <div className="lp-toast" role="status">
      <Icon name="checkCircle" size={15} /> {toast}
    </div>
  )
}
