// Photos of dish types, kept apart from the dataset (which has no images).
// Only photos listed in dishPhotos.js are used: each one was looked at and
// shows that dish. Sources and licences: public/images/CREDITS.md.

import { COVERS, PHOTOS } from './dishPhotos.js'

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

// a second photo of the same cuisine, shown if the first one does not load
export const CUISINE_FALLBACK = {
  'South Indian': 'Idli Sambar',
  Chinese: 'Veg Manchurian',
  'Street Food': 'Vada Pav',
  Healthy: 'Sprouts Chaat',
  'North Indian': 'Dal Makhani',
  Seafood: 'Fish Fry',
  Biryani: 'Veg Dum Biryani',
  Desserts: 'Rasmalai',
}

// the dishes each cuisine's restaurants serve in the dataset
export const CUISINE_DISHES = {
  'South Indian': ['Masala Dosa', 'Idli Sambar', 'Medu Vada', 'Mysore Masala Dosa', 'Rava Upma', 'Lemon Rice', 'Chettinad Chicken'],
  Chinese: ['Veg Hakka Noodles', 'Veg Manchurian', 'Schezwan Fried Rice', 'Chilli Paneer', 'Kung Pao Chicken', 'Egg Fried Rice'],
  'Street Food': ['Pani Puri', 'Vada Pav', 'Pav Bhaji', 'Chicken Kathi Roll', 'Bhel Puri', 'Dabeli'],
  Healthy: ['Quinoa Salad', 'Grilled Chicken Bowl', 'Sprouts Chaat', 'Paneer Tikka Salad', 'Millet Khichdi'],
  'North Indian': ['Paneer Butter Masala', 'Butter Chicken', 'Chole Bhature', 'Dal Makhani', 'Rogan Josh', 'Aloo Paratha', 'Kadai Paneer', 'Jeera Rice'],
  Seafood: ['Prawn Curry', 'Fish Fry', 'Crab Masala', 'Veg Thali'],
  Biryani: ['Hyderabadi Chicken Biryani', 'Mutton Biryani', 'Egg Biryani', 'Veg Dum Biryani', 'Paneer Biryani'],
  Desserts: ['Gulab Jamun', 'Rasmalai', 'Chocolate Brownie', 'Fruit Custard', 'Peanut Chikki'],
}

// Seafood has few dishes to choose from and one of them (Veg Thali) is not a
// picture of seafood, so its covers are listed separately, with platters.
const COVER_POOL = {
  Seafood: ['Seafood Thali', 'Prawn Curry', 'Mangalorean Seafood Platter', 'Fish Fry', 'Fried Fish Thali', 'Crab Masala'],
}

// Cover picture for a restaurant, chosen by its cuisine in the dataset (never by
// its name): usually one of that cuisine's dishes, so that restaurants of one
// cuisine do not all look alike. The dataset hands out
// cuisines eight at a time, hence the division: neighbours get different ones.
// The choice depends only on source_id, so it never changes between visits.
export function restaurantCover(restaurant) {
  const pool = COVER_POOL[restaurant.cuisine] || CUISINE_DISHES[restaurant.cuisine]
  if (!pool) return { name: restaurant.cuisine, fallbackName: undefined }
  const number = Number(String(restaurant.source_id || '').replace(/\D/g, '')) || 1
  const at = Math.floor((number - 1) / 8) % pool.length
  return { name: pool[at], fallbackName: pool[(at + 1) % pool.length] }
}

// which cuisine a dish belongs to (dish responses do not say)
export function cuisineOfDish(name) {
  const dish = baseDishName(name)
  return Object.keys(CUISINE_DISHES).find((c) => CUISINE_DISHES[c].includes(dish)) || ''
}

// "Idli Sambar (Combo)", "Idli Sambar (Large)" and "Veg Thali (Coastal) (Special)"
// are variants of the dish named before the brackets
export function baseDishName(name) {
  return String(name || '').replace(/(\s*\([^)]*\))+\s*$/, '').trim()
}

// { dish, src, srcSet } for a dish or cover name, or null when there is no checked photo
export function dishPhoto(name) {
  const dish = baseDishName(name)
  const slug = Object.hasOwn(PHOTOS, dish) ? PHOTOS[dish] : Object.hasOwn(COVERS, dish) ? COVERS[dish] : ''
  if (!slug) return null
  const file = `${BASE}images/dishes/${slug}`
  return { dish, src: `${file}-640.webp`, srcSet: `${file}-320.webp 320w, ${file}-640.webp 640w` }
}
