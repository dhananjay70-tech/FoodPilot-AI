// Photos of dish types, kept apart from the dataset (which has no images).
// Only photos listed in dishPhotos.js are used: each one was looked at and
// shows that dish. Sources and licences: public/images/CREDITS.md.

import { PHOTOS } from './dishPhotos.js'

const BASE = (import.meta.env && import.meta.env.BASE_URL) || '/'

// the picture that stands for each cuisine on category and restaurant cards
export const CUISINE_PHOTO = {
  'South Indian': 'Masala Dosa',
  Chinese: 'Veg Hakka Noodles',
  'Street Food': 'Pani Puri',
  Healthy: 'Quinoa Salad',
  'North Indian': 'Paneer Butter Masala',
  Seafood: 'Prawn Curry',
  Biryani: 'Hyderabadi Chicken Biryani',
  Desserts: 'Gulab Jamun',
}

// "Idli Sambar (Combo)" and "Idli Sambar (Large)" are the same dish
export function baseDishName(name) {
  return String(name || '').replace(/\s*\([^)]*\)\s*$/, '').trim()
}

// { dish, src, srcSet } for a dish name, or null when there is no checked photo
export function dishPhoto(name) {
  const dish = baseDishName(name)
  if (!Object.hasOwn(PHOTOS, dish)) return null
  const file = `${BASE}images/dishes/${PHOTOS[dish]}`
  return { dish, src: `${file}-640.webp`, srcSet: `${file}-320.webp 320w, ${file}-640.webp 640w` }
}
