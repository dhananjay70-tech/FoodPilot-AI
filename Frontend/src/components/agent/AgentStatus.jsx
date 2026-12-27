const LABELS = {
  idle: 'Ready',
  listening: 'Listening…',
  hearing: 'Hearing you…',
  interrupted: 'Interrupted — go ahead',
  thinking: 'Thinking…',
  speaking: 'Speaking…',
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
