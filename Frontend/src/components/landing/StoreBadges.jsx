const PLAY = (
  <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true">
    <path d="M3.6 1.8 13.8 12 3.6 22.2a2 2 0 0 1-.6-1.4V3.2c0-.5.2-1 .6-1.4z" fill="#32BBFF" />
    <path d="M17.2 8.6 13.8 12l3.4 3.4 3.9-2.2c.8-.5.8-2 0-2.4z" fill="#FFCE00" />
    <path d="M3.6 22.2 13.8 12l3.4 3.4-12 6.8c-.6.4-1.2.3-1.6 0z" fill="#FF3A44" />
    <path d="M17.2 8.6 5.2 1.8c-.3-.3-1-.4-1.6 0L13.8 12z" fill="#00F076" />
  </svg>
)

const APPLE = (
  <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M18.7 19.5c-.8 1.2-1.7 2.4-3 2.5-1.4 0-1.8-.8-3.3-.8s-2 .8-3.3.8c-1.3 0-2.3-1.3-3.1-2.5C4.3 17 2.9 12.500 4.7 9.4c.9-1.5 2.4-2.5 4.1-2.5 1.3 0 2.5.9 3.3.9s2.300-1.100 3.8-.9c.7 0 2.500.3 3.600 2-.1.1-2.200 1.300-2.100 3.800 0 3 2.600 4 2.700 4-.1.100-.4 1.400-1.400 2.800M16 6.300c.6-.8 1.100-1.900 1-2.900-.9 0-2 .6-2.700 1.400-.6.7-1.100 1.800-1 2.800 1 .1 2.100-.5 2.700-1.300z" />
  </svg>
)

// There is no mobile app yet, and the buttons say so.
export default function StoreBadges({ onToast }) {
  const notYet = () => onToast("The mobile app isn't available yet.")
  return (
    <div className="lx-stores">
      <button type="button" onClick={notYet}>
        {PLAY}
        <span><small>Coming soon on</small>Google Play</span>
      </button>
      <button type="button" onClick={notYet}>
        {APPLE}
        <span><small>Coming soon on the</small>App Store</span>
      </button>
    </div>
  )
}
