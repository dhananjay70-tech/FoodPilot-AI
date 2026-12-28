import { useEffect, useRef, useState } from 'react'
import Icon from './Icon'
import { dishPhoto } from '../../lib/dishImages'

// how long a picture on screen may take before it counts as failed
const LOAD_TIMEOUT_MS = 15000

// A photo of the dish type (not of one restaurant's plate). If it fails to load,
// `fallbackName` is tried (used for cuisine pictures, where a second dish of the
// same cuisine is still accurate). A request that never answers counts as a
// failure too. Without a photo that loads, a panel is shown,
// labelled and tinted for `cuisine` when given, never a broken image. The box
// keeps its size throughout.
export default function DishImage({ name, fallbackName, cuisine = '', sizes = '320px', className = '', alt }) {
  const [broken, setBroken] = useState([])
  const [loaded, setLoaded] = useState('')
  const photo = [dishPhoto(name), dishPhoto(fallbackName)].find((p) => p && !broken.includes(p.src))
  const state = !photo ? 'failed' : loaded === photo.src ? 'ready' : 'loading'

  // Lazy pictures far down the page have not been asked for yet, so the clock
  // starts only when the box is near the screen.
  const box = useRef(null)
  const waiting = state === 'loading' ? photo.src : ''
  useEffect(() => {
    if (!waiting) return undefined
    let timer
    const watch = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) timer ??= setTimeout(() => setBroken((list) => [...list, waiting]), LOAD_TIMEOUT_MS)
    }, { rootMargin: '100px' })
    watch.observe(box.current)
    return () => { watch.disconnect(); clearTimeout(timer) }
  }, [waiting])

  // a cached photo can be complete before React attaches onLoad
  const seeLoaded = (node) => {
    if (node?.complete && node.naturalWidth && state === 'loading') setLoaded(photo.src)
  }

  // alt="" marks a decorative picture, so its stand-in is hidden too
  const panelLabel = alt === ''
    ? { 'aria-hidden': true }
    : { role: 'img', 'aria-label': `No photo of ${name}` }

  return (
    <span ref={box} className={`lx-img lx-img-${state} ${className}`}>
      {photo ? (
        <img
          key={photo.src}
          ref={seeLoaded}
          src={photo.src}
          srcSet={photo.srcSet}
          sizes={sizes}
          alt={alt ?? `${photo.dish} (illustrative photo)`}
          loading="lazy"
          decoding="async"
          onLoad={() => setLoaded(photo.src)}
          onError={() => setBroken((list) => [...list, photo.src])}
        />
      ) : (
        <span className="lx-img-fallback" data-cuisine={cuisine || undefined} {...panelLabel}>
          <Icon name="utensilsCrossed" size={26} />
          {cuisine && <span className="lx-img-caption">{cuisine}</span>}
        </span>
      )}
    </span>
  )
}
