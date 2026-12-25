const LABELS = {
  idle: 'Ready when you are',
  listening: 'Listening…',
  thinking: 'Thinking…',
  speaking: 'Responding…',
  error: 'Something went wrong',
}

export default function AgentStatus({ status }) {
  return (
    <div className={`agent-status agent-status-${status}`} role="status" aria-live="polite">
      <span className="agent-status-dot" />
      {LABELS[status] || LABELS.idle}
    </div>
  )
}
