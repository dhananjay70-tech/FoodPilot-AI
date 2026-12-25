// pf4 landing-page mock catalog — Swappable for the FastAPI catalog later.
// Mirrors the reference prototype's shape: dishes carry everything the
// meal cards need (veg dot uses vegType; aiMatch is a demo score, not a
// backend metric).

const img = (id, w = 700) =>
  `https://images.unsplash.com/${id}?auto=format&fit=crop&w=${w}&q=80`

export const CATEGORIES = [
  { id: 'all', name: 'All', img: img('photo-1504674900247-0877df9cc836', 200) },
  { id: 'Biryani', name: 'Biryani', img: img('photo-1563379091339-03b21ab4a4f8', 200) },
  { id: 'Pizza', name: 'Pizza', img: img('photo-1513104890138-7c749659a591', 200) },
  { id: 'North Indian', name: 'North Indian', img: img('photo-1567188040759-fb8a883dc6d8', 200) },
  { id: 'Burgers', name: 'Burgers', img: img('photo-1568901346375-23c9450c58cd', 200) },
  { id: 'South Indian', name: 'South Indian', img: img('photo-1668236543090-82eba5ee5976', 200) },
  { id: 'Chinese', name: 'Chinese', img: img('photo-1625220194771-7ebdea0b70b9', 200) },
  { id: 'Healthy Bowls', name: 'Healthy Bowls', img: img('photo-1546069901-ba9599a7e63c', 200) },
  { id: 'Desserts', name: 'Desserts', img: img('photo-1551024601-bec78aea704b', 200) },
  { id: 'Thali', name: 'Thali', img: img('photo-1610057099443-fde8c4d50f91', 200) },
]

export const DISHES = [
  {
    id: 1, name: 'Hyderabadi Royal Dum Biryani', restaurant: 'Biryani Blues AI Kitchen',
    category: 'Biryani', price: 249, costForTwo: 450, rating: 4.6, time: 24,
    vegType: 'nonveg', discount: '50% OFF up to ₹100', aiMatch: 98,
    cuisines: 'Biryani, Mughlai, Spicy',
    img: img('photo-1563379091339-03b21ab4a4f8'),
  },
  {
    id: 2, name: 'Farmhouse Cheese Burst Pizza', restaurant: 'Oven Story Express',
    category: 'Pizza', price: 289, costForTwo: 500, rating: 4.4, time: 26,
    vegType: 'veg', discount: '60% OFF up to ₹120', aiMatch: 95,
    cuisines: 'Pizza, Italian, Cheesy',
    img: img('photo-1513104890138-7c749659a591'),
  },
  {
    id: 3, name: 'Smoky Paneer Tikka Masala Bowl', restaurant: 'Punjab Grill Express',
    category: 'North Indian', price: 229, costForTwo: 400, rating: 4.5, time: 21,
    vegType: 'veg', discount: '40% OFF up to ₹80', aiMatch: 97,
    cuisines: 'North Indian, Spicy, Paneer',
    img: img('photo-1567188040759-fb8a883dc6d8'),
  },
  {
    id: 4, name: 'High-Protein Quinoa & Grill Bowl', restaurant: 'EatFit Pilot Bowls',
    category: 'Healthy Bowls', price: 279, costForTwo: 520, rating: 4.7, time: 19,
    vegType: 'veg', discount: 'Flat ₹120 OFF', aiMatch: 99,
    cuisines: 'Healthy, Protein, Salad',
    img: img('photo-1546069901-ba9599a7e63c'),
  },
  {
    id: 5, name: 'Crispy Double Cheese Burger Meal', restaurant: 'Burger Singh Craft',
    category: 'Burgers', price: 199, costForTwo: 350, rating: 4.3, time: 22,
    vegType: 'nonveg', discount: 'Free Fries on ₹299', aiMatch: 92,
    cuisines: 'Burgers, Fast Food, Cheesy',
    img: img('photo-1568901346375-23c9450c58cd'),
  },
  {
    id: 6, name: 'Mysore Masala Dosa & Filter Coffee', restaurant: 'Sagar Ratna Heritage',
    category: 'South Indian', price: 179, costForTwo: 320, rating: 4.5, time: 25,
    vegType: 'veg', discount: '20% OFF', aiMatch: 91,
    cuisines: 'South Indian, Dosa, Breakfast',
    img: img('photo-1668236543090-82eba5ee5976'),
  },
  {
    id: 7, name: 'Steamed Darjeeling Momos Platter', restaurant: 'Wow! Momo Station',
    category: 'Chinese', price: 169, costForTwo: 300, rating: 4.2, time: 28,
    vegType: 'veg', discount: '50% OFF up to ₹90', aiMatch: 89,
    cuisines: 'Chinese, Momos, Spicy',
    img: img('photo-1625220194771-7ebdea0b70b9'),
  },
  {
    id: 8, name: 'Belgian Choco Lava & Donut Box', restaurant: 'Sweet Truth Desserts',
    category: 'Desserts', price: 219, costForTwo: 380, rating: 4.6, time: 20,
    vegType: 'veg', discount: 'FREE DELIVERY', aiMatch: 94,
    cuisines: 'Desserts, Sweet, Bakery',
    img: img('photo-1551024601-bec78aea704b'),
  },
  {
    id: 9, name: 'Royal Maharaja Veg Thali', restaurant: 'Haldiram Pilot Kitchen',
    category: 'Thali', price: 299, costForTwo: 550, rating: 4.5, time: 32,
    vegType: 'veg', discount: 'Flat ₹75 OFF', aiMatch: 93,
    cuisines: 'Thali, North Indian, Comfort',
    img: img('photo-1610057099443-fde8c4d50f91'),
  },
]

export const HERO_IMAGE = img('photo-1504674900247-0877df9cc836', 1800)
export const APP_PREVIEW_IMAGE = img('photo-1563379091339-03b21ab4a4f8', 400)

export const LOCATIONS = [
  'Sohna Road, Gurugram',
  'Cyber Hub, DLF Phase 2',
  'Indiranagar, Bengaluru',
  'Connaught Place, Delhi',
  'Bandra West, Mumbai',
]
