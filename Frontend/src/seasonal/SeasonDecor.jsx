import { THEMES } from './themes'

// Purely decorative: hidden from screen readers, never takes a click, and
// still for visitors who ask for reduced motion (see landing.css).
const PIECES = Array.from({ length: 18 }, (_, i) => ({
  left: (i * 37 + 7) % 100,
  delay: -((i * 1.7) % 11),
  duration: 9 + (i % 6) * 1.6,
  size: 10 + (i % 4) * 4,
}))

const SPLASH = ['#f43f5e', '#8b5cf6', '#22c55e', '#f59e0b', '#06b6d4']

export default function SeasonDecor({ theme }) {
  if (theme.decor === 'none' && !theme.ornaments) return null
  return (
    <div className="lx-decor" aria-hidden="true">
      {theme.decor !== 'none' && PIECES.map((p, i) => (
        <span
          key={i}
          className={`lx-piece lx-piece-${theme.decor}`}
          style={{
            left: `${p.left}%`,
            fontSize: p.size,
            animationDelay: `${p.delay}s`,
            animationDuration: `${p.duration}s`,
            color: theme.decor === 'colors' ? SPLASH[i % SPLASH.length] : undefined,
          }}
        >
          {theme.glyphs[i % theme.glyphs.length]}
        </span>
      ))}
      {theme.ornaments && <div className="lx-ornaments">{theme.ornaments}</div>}
    </div>
  )
}

// development builds only
export function ThemePreview({ value, onChange }) {
  return (
    <label className="lx-preview">
      Theme preview
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {Object.entries(THEMES).map(([id, t]) => <option key={id} value={id}>{t.label}</option>)}
      </select>
    </label>
  )
}
