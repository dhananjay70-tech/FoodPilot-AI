import { useEffect } from 'react'

// Fades `.lx-reveal` blocks in as they scroll into view.
export function useReveal() {
  useEffect(() => {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (!e.isIntersecting) return
        e.target.classList.add('visible')
        observer.unobserve(e.target)
      })
    }, { threshold: 0.08 })
    document.querySelectorAll('.lx-reveal').forEach((el) => observer.observe(el))
    return () => observer.disconnect()
  }, [])
}
