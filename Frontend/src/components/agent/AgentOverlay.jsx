import { useEffect } from 'react'
import { createPortal } from 'react-dom'
import AgentShell from './AgentShell'

// pf6 — full-screen AI agent workspace opened from the landing hero.
// A presentation shell around the same chat context and components as the
// Agent page — not a second agent.
export default function AgentOverlay({ open, onClose, onNavigate }) {
  useEffect(() => {
    if (!open) return
    function onKey(e) { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', onKey)
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = prev
    }
  }, [open, onClose])

  if (!open) return null

  return createPortal(
    <div className="ao-backdrop">
      <div className="ao-shell" role="dialog" aria-modal="true" aria-label="AI Food Assistant">
        <AgentShell onClose={onClose} onNavigate={(view) => { onClose(); onNavigate(view) }} />
      </div>
    </div>,
    document.body,
  )
}
