import { useState } from 'react'
import Icon from './Icon'
import { dishPhoto } from '../../lib/dishImages'

// A photo of the dish type (not of one restaurant's plate). Without a checked
// photo, or if it fails to load, a neutral panel is shown: never another
// dish's picture and never a broken image. The box keeps its size throughout.
export default function DishImage({ name, sizes = '320px', className = '', alt }) {
  const photo = dishPhoto(name)
  const [status, setStatus] = useState({ src: '', state: 'loading' })
  const src = photo?.src || ''
  const state = !photo ? 'failed' : status.src === src ? status.state : 'loading'

  // a cached photo can be complete before React attaches onLoad
  const seeLoaded = (node) => {
    if (node?.complete && node.naturalWidth && state === 'loading') setStatus({ src, state: 'ready' })
  }

  return (
    <span className={`lx-img lx-img-${state} ${className}`}>
      {state === 'failed' ? (
        <span className="lx-img-fallback" role="img" aria-label={`No photo of ${name}`}>
          <Icon name="utensilsCrossed" size={26} />
        </span>
      ) : (
        <img
          ref={seeLoaded}
          src={photo.src}
          srcSet={photo.srcSet}
          sizes={sizes}
          alt={alt ?? `${photo.dish} (illustrative photo)`}
          loading="lazy"
          decoding="async"
          onLoad={() => setStatus({ src, state: 'ready' })}
          onError={() => setStatus({ src, state: 'failed' })}
        />
      )}
    </span>
  )
}
