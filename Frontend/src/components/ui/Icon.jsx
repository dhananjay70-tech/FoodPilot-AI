// Inline SVG icon set (stroke style, 24px grid). No icon font or emoji.
const PATHS = {
  bowl: (
    <>
      <path d="M4 12h16a8 8 0 0 1-16 0z" />
      <path d="M9 8c0-1.6 1-2.2 1-3.8M13.5 8c0-1.6 1-2.2 1-3.8" />
    </>
  ),
  plus: <path d="M12 5v14M5 12h14" />,
  help: <path d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.2 9.2a2.8 2.8 0 1 1 3.9 2.6c-.7.3-1.1.9-1.1 1.7M12 17h.01" />,
  waveform: <path d="M4 10v4M8 6.5v11M12 3.5v17M16 7.5v9M20 10v4" />,
  bulb: <path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z" />,
  spark: <path d="M12 3l1.9 5.4L19.5 10l-5.6 1.7L12 17.2l-1.9-5.5L4.5 10l5.6-1.6z" />,
  utensils: (
    <>
      <path d="M7 3v6a2 2 0 0 0 2 2v10M7 3v4M11 3v4" />
      <path d="M16 3c-1.8 0-2.5 1.6-2.5 3.8S14.2 10.5 16 10.5V21" />
    </>
  ),
  box: (
    <>
      <path d="M3.5 8l8.5-4.5L20.5 8v8l-8.5 4.5L3.5 16z" />
      <path d="M3.5 8l8.5 4.5L20.5 8M12 12.5V21" />
    </>
  ),
  user: (
    <>
      <circle cx="12" cy="8" r="3.8" />
      <path d="M4.5 20.5c.8-3.6 3.8-5.7 7.5-5.7s6.7 2.1 7.5 5.7" />
    </>
  ),
  logout: (
    <>
      <path d="M9.5 21H5.5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
      <path d="M16 17l5-5-5-5M21 12H9.5" />
    </>
  ),
  check: <path d="M4.5 12.5l5 5L19.5 7" />,
  send: (
    <>
      <path d="M22 2L11 13" />
      <path d="M22 2l-7 20-4-9-9-4z" />
    </>
  ),
  minus: <path d="M5 12h14" />,
  x: <path d="M6 6l12 12M18 6L6 18" />,
  alert: (
    <>
      <path d="M12 4L2.8 19.5h18.4z" />
      <path d="M12 10v4M12 17.2v.3" />
    </>
  ),
  basket: (
    <>
      <path d="M5 8h14l-1.2 12.2a1.8 1.8 0 0 1-1.8 1.6H8a1.8 1.8 0 0 1-1.8-1.6z" />
      <path d="M8.5 10V6.5a3.5 3.5 0 0 1 7 0V10" />
    </>
  ),
  grid: (
    <>
      <rect x="3.5" y="3.5" width="7" height="7" rx="1.5" />
      <rect x="13.5" y="3.5" width="7" height="7" rx="1.5" />
      <rect x="3.5" y="13.5" width="7" height="7" rx="1.5" />
      <rect x="13.5" y="13.5" width="7" height="7" rx="1.5" />
    </>
  ),
  store: (
    <>
      <path d="M4 9.5L5.5 4h13L20 9.5" />
      <path d="M4 9.5h16V20H4z" />
      <path d="M9.5 20v-6h5v6" />
    </>
  ),
  trending: <path d="M3 17l6-6 4 4 8-8M21 7h-5M21 7v5" />,
  clock: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M12 7.5V12l3 2" />
    </>
  ),
  receipt: (
    <>
      <path d="M6 3h12v18l-2-1.4L14 21l-2-1.4L10 21l-2-1.4L6 21z" />
      <path d="M9 8h6M9 12h6" />
    </>
  ),
  /* pf4 landing icons */
  flame: <path d="M12 3c1 3-1.5 4.5-1.5 7a4.5 4.5 0 0 0 9 .5C21 7 17 4 12 3zM8.5 14.5A5 5 0 0 0 12 21a5 5 0 0 0 5-6.5c-.8 1.6-2 2.4-2 2.4s.3-2.4-1-4.4" />,
  mapPin: (
    <>
      <path d="M12 21s-7-5.6-7-11a7 7 0 0 1 14 0c0 5.4-7 11-7 11z" />
      <circle cx="12" cy="10" r="2.6" />
    </>
  ),
  search: (
    <>
      <circle cx="11" cy="11" r="7" />
      <path d="M20.5 20.5L16.5 16.5" />
    </>
  ),
  sparkles: (
    <>
      <path d="M12 4l1.7 4.6L18.5 10l-4.8 1.4L12 16l-1.7-4.6L5.5 10l4.8-1.4z" />
      <path d="M18.5 15.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z" />
    </>
  ),
  badgePercent: (
    <>
      <path d="M4 7.5A1.5 1.5 0 0 1 5.5 6H12a8 8 0 0 1 7.4 5 8 8 0 0 1-7.4 5H5.5A1.5 1.5 0 0 1 4 14.5z" />
      <path d="M9.5 9.5l5 5M14.5 9.5l-5 5" />
    </>
  ),
  copy: (
    <>
      <rect x="9" y="9" width="12" height="12" rx="2" />
      <path d="M5 15H4.5A1.5 1.5 0 0 1 3 13.5v-9A1.5 1.5 0 0 1 4.5 3h9A1.5 1.5 0 0 1 15 4.5V5" />
    </>
  ),
  bike: (
    <>
      <circle cx="6" cy="17" r="3.2" />
      <circle cx="18" cy="17" r="3.2" />
      <path d="M6 17l3.5-7h5l3.5 7M9.5 10L8 6.5h3M14.5 10l1.5-3.5" />
    </>
  ),
  play: <path d="M7 4.5v15l12-7.5z" />,
  smartphone: (
    <>
      <rect x="7" y="2.5" width="10" height="19" rx="2.5" />
      <path d="M10.5 18.5h3" />
    </>
  ),
  instagram: (
    <>
      <rect x="3.5" y="3.5" width="17" height="17" rx="4.5" />
      <circle cx="12" cy="12" r="4" />
      <circle cx="17.2" cy="6.8" r="1" fill="currentColor" stroke="none" />
    </>
  ),
  twitter: <path d="M4 4l7.2 9.3L4.4 20h2.5l5.4-5.6L16.8 20H20l-7.5-9.7L19.3 4h-2.5l-4.9 5.1L8.2 4z" />,
  linkedin: (
    <>
      <rect x="3.5" y="3.5" width="17" height="17" rx="3" />
      <path d="M8 10.5V17M8 7.4v.1M12 17v-3.8c0-1.4 1-2.4 2.4-2.4s2.3.9 2.3 2.3V17" />
    </>
  ),
  checkCircle: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M8.5 12.2l2.4 2.4 4.6-5" />
    </>
  ),
  utensilsCrossed: (
    <>
      <path d="M7 3v6a2 2 0 0 0 2 2v10M7 3v4M11 3v4" />
      <path d="M16 3c-1.8 0-2.5 1.6-2.5 3.8S14.2 10.5 16 10.5V21" />
      <path d="M4 21h16" />
    </>
  ),
  star: <path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8L3.5 9.7l5.9-.9z" />,
  arrowLeft: <path d="M19 12H5M11 6l-6 6 6 6" />,
  /* pf5 super-app icons */
  home: <path d="M4 11.5L12 4l8 7.5M6.5 9.8V20h11V9.8" />,
  heart: <path d="M12 20.5s-8-4.9-8-10.5A4.4 4.4 0 0 1 12 7a4.4 4.4 0 0 1 8 3c0 5.6-8 10.5-8 10.5z" />,
  pieChart: (
    <>
      <path d="M12 3v9h9a9 9 0 1 1-9-9z" />
      <path d="M12 3a9 9 0 0 1 9 9h-9z" />
    </>
  ),
  compass: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M15.5 8.5l-2 5-5 2 2-5z" />
    </>
  ),
  refreshCw: <path d="M20 12a8 8 0 1 1-2.3-5.6M20 4v4h-4" />,
  crown: <path d="M4 8l3.5 4L12 5l4.5 7L20 8l-1.5 10h-13z" />,
  phone: <path d="M5 4h4l1.5 4.5L8 10a12 12 0 0 0 6 6l1.5-2.5L20 15v4a2 2 0 0 1-2.2 2A16.5 16.5 0 0 1 3 6.2 2 2 0 0 1 5 4z" />,
  map: <path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2zM9 4v14M15 6v14" />,
  wand: <path d="M6 21L18 9M14 4l.8 2.2L17 7l-2.2.8L14 10l-.8-2.2L11 7l2.2-.8zM19 13l.6 1.6 1.6.6-1.6.6L19 17.4l-.6-1.6-1.6-.6 1.6-.6z" />,
  /* pf5 redesign icons */
  bell: (
    <>
      <path d="M6 9.5a6 6 0 0 1 12 0c0 4.5 1.6 5.7 2 6.5H4c.4-.8 2-2 2-6.5" />
      <path d="M10.3 19a1.8 1.8 0 0 0 3.4 0" />
    </>
  ),
  settings: (
    <>
      <circle cx="12" cy="12" r="3.2" />
      <path d="M12 2.8v2.4M12 18.8v2.4M4.9 4.9l1.7 1.7M17.4 17.4l1.7 1.7M2.8 12h2.4M18.8 12h2.4M4.9 19.1l1.7-1.7M17.4 6.6l1.7-1.7" />
    </>
  ),
  menu: <path d="M4 7h16M4 12h16M4 17h16" />,
  /* p9 agent voice icons */
  mic: (
    <>
      <rect x="9" y="3" width="6" height="11" rx="3" />
      <path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3" />
    </>
  ),
  volume: (
    <>
      <path d="M4 9.5v5h3.5L12 19V5L7.5 9.5z" />
      <path d="M15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a8 8 0 0 1 0 11" />
    </>
  ),
  mute: (
    <>
      <path d="M4 9.5v5h3.5L12 19V5L7.5 9.5z" />
      <path d="M16 9.5l5 5M21 9.5l-5 5" />
    </>
  ),
  stop: <rect x="6.5" y="6.5" width="11" height="11" rx="2" />,
  refresh: <path d="M20 12a8 8 0 1 1-2.3-5.6M20 4v4h-4" />,
  navigation: <path d="M3 11l18-8-8 18-2.5-7.5z" />,
  edit: <path d="M4 20h4L19.5 8.5a2.1 2.1 0 0 0-3-3L5 17zM13.5 6.5l3 3" />,
  list: <path d="M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01" />,
  lock: <path d="M7 11V8a5 5 0 0 1 10 0v3M6 11h12v9H6z" />,
}

export default function Icon({ name, size = 16, strokeWidth = 2, className = '', ...rest }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
      {...rest}
    >
      {PATHS[name]}
    </svg>
  )
}
