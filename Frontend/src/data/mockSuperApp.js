// pf5 super-app mock catalog — restaurants with menus, orders, planner
// options and upsells. Isolated so it can be swapped for FastAPI data.

const img = (id, w = 700) =>
  `https://images.unsplash.com/${id}?auto=format&fit=crop&w=${w}&q=80`

export const SA_CATEGORIES = [
  { id: 'all', name: 'All', img: img('photo-1504674900247-0877df9cc836', 200) },
  { id: 'Biryani', name: 'Biryani', img: img('photo-1563379091339-03b21ab4a4f8', 200) },
  { id: 'Pizza', name: 'Pizza', img: img('photo-1513104890138-7c749659a591', 200) },
  { id: 'Burgers', name: 'Burgers', img: img('photo-1568901346375-23c9450c58cd', 200) },
  { id: 'North Indian', name: 'North Indian', img: img('photo-1567188040759-fb8a883dc6d8', 200) },
  { id: 'Healthy Bowls', name: 'Healthy Bowls', img: img('photo-1546069901-ba9599a7e63c', 200) },
  { id: 'Momos', name: 'Momos', img: img('photo-1625220194771-7ebdea0b70b9', 200) },
  { id: 'Desserts', name: 'Desserts', img: img('photo-1551024601-bec78aea704b', 200) },
  { id: 'Chai & Snacks', name: 'Chai & Snacks', img: img('photo-1561336313-0bd5e0b27ec8', 200) },
]

export const SA_RESTAURANTS = [
  {
    id: 'r1', name: 'Biryani By Kilo', category: 'Biryani', rating: 4.6, time: 22, dist: '1.8 km',
    isVeg: false, price: 249, protein: 28, kcal: 560, discount: '50% OFF up to ₹100', aiMatch: 98,
    aiTag: 'Matches your spicy dinner history',
    img: img('photo-1563379091339-03b21ab4a4f8'),
    menu: [
      { id: 'm1', name: 'Hyderabadi Dum Biryani', desc: 'Slow-cooked in earthen handi with saffron & mint.', price: 249, isVeg: false },
      { id: 'm2', name: 'Paneer Subz Handi Biryani', desc: 'Chargrilled paneer layered with long-grain basmati.', price: 229, isVeg: true },
    ],
  },
  {
    id: 'r2', name: 'EatFit AI Bowls', category: 'Healthy Bowls', rating: 4.8, time: 18, dist: '1.2 km',
    isVeg: true, price: 269, protein: 38, kcal: 480, discount: 'Flat ₹120 OFF', aiMatch: 99,
    aiTag: 'Best high-protein pick today',
    img: img('photo-1546069901-ba9599a7e63c'),
    menu: [
      { id: 'm3', name: 'Tandoori Paneer Quinoa Bowl', desc: '38g protein with roasted veggies & mint yogurt.', price: 269, isVeg: true },
      { id: 'm4', name: 'Mediterranean Chickpea Bowl', desc: 'Light, fiber-rich evening bowl.', price: 219, isVeg: true },
    ],
  },
  {
    id: 'r3', name: 'Oven Story Pizza', category: 'Pizza', rating: 4.4, time: 26, dist: '2.4 km',
    isVeg: true, price: 289, protein: 19, kcal: 640, discount: '60% OFF up to ₹120', aiMatch: 94,
    aiTag: 'Top late-night cheesy craving',
    img: img('photo-1513104890138-7c749659a591'),
    menu: [
      { id: 'm5', name: 'Farmhouse Cheese Burst', desc: 'Loaded mozzarella with bell peppers & olives.', price: 289, isVeg: true },
      { id: 'm6', name: 'Peri-Peri Paneer Pizza', desc: 'Fiery peri-peri base with crispy onions.', price: 299, isVeg: true },
    ],
  },
  {
    id: 'r4', name: 'Burger Singh Craft', category: 'Burgers', rating: 4.3, time: 21, dist: '1.5 km',
    isVeg: false, price: 199, protein: 26, kcal: 540, discount: 'FREE FRIES on ₹299', aiMatch: 91,
    aiTag: 'Great value under ₹250',
    img: img('photo-1568901346375-23c9450c58cd'),
    menu: [
      { id: 'm7', name: 'Udta Punjab Burger', desc: 'Double spiced patty with house makhani sauce.', price: 199, isVeg: false },
      { id: 'm8', name: 'Crispy Aloo Crunch Burger', desc: 'Classic Indian spiced herb patty.', price: 149, isVeg: true },
    ],
  },
  {
    id: 'r5', name: 'Punjab Grill Express', category: 'North Indian', rating: 4.7, time: 24, dist: '2.1 km',
    isVeg: true, price: 239, protein: 24, kcal: 520, discount: '40% OFF up to ₹80', aiMatch: 96,
    aiTag: 'Loved by 4.7★ diners near you',
    img: img('photo-1567188040759-fb8a883dc6d8'),
    menu: [
      { id: 'm9', name: 'Smoky Paneer Tikka Masala', desc: 'Rich tomato gravy with charcoal-grilled paneer.', price: 239, isVeg: true },
      { id: 'm10', name: 'Dal Makhani & 2 Butter Naan', desc: 'Overnight slow-simmered black lentils.', price: 259, isVeg: true },
    ],
  },
  {
    id: 'r6', name: 'Wow! Momo Station', category: 'Momos', rating: 4.2, time: 23, dist: '1.9 km',
    isVeg: true, price: 169, protein: 14, kcal: 390, discount: '50% OFF up to ₹90', aiMatch: 90,
    aiTag: 'Fast & spicy under ₹200',
    img: img('photo-1625220194771-7ebdea0b70b9'),
    menu: [
      { id: 'm11', name: 'Darjeeling Veg Momos (8 pcs)', desc: 'Served with fiery red chili chutney.', price: 169, isVeg: true },
      { id: 'm12', name: 'Schezwan Pan-Tossed Momos', desc: 'Tossed in spicy garlic schezwan glaze.', price: 199, isVeg: true },
    ],
  },
  {
    id: 'r7', name: 'Sweet Truth Desserts', category: 'Desserts', rating: 4.6, time: 19, dist: '1.4 km',
    isVeg: true, price: 189, protein: 5, kcal: 460, discount: 'FREE DELIVERY', aiMatch: 93,
    aiTag: 'Top post-dinner sweet pick',
    img: img('photo-1551024601-bec78aea704b'),
    menu: [
      { id: 'm13', name: 'Belgian Choco Lava Cake', desc: 'Warm molten dark chocolate center.', price: 129, isVeg: true },
      { id: 'm14', name: 'Assorted Donut Box (2 pcs)', desc: 'Glazed chocolate & hazelnut crunch.', price: 189, isVeg: true },
    ],
  },
  {
    id: 'r8', name: 'Chaayos Chai & Snacks', category: 'Chai & Snacks', rating: 4.5, time: 17, dist: '0.9 km',
    isVeg: true, price: 149, protein: 8, kcal: 310, discount: '20% OFF', aiMatch: 92,
    aiTag: 'Super fast 17 min delivery',
    img: img('photo-1561336313-0bd5e0b27ec8'),
    menu: [
      { id: 'm15', name: 'Desi Masala Chai Flask', desc: 'Fresh ginger, cardamom & cinnamon brew.', price: 149, isVeg: true },
      { id: 'm16', name: 'Bun Maska & Samosa Combo', desc: 'Evening snack classic.', price: 129, isVeg: true },
    ],
  },
]

export const SA_ORDERS = [
  { id: '#FP-9042', restId: 'r1', restaurant: 'Biryani By Kilo', item: 'Hyderabadi Dum Biryani', total: 249, status: 'On the way', date: 'Today, 8:15 PM', rating: 0 },
  { id: '#FP-8994', restId: 'r2', restaurant: 'EatFit AI Bowls', item: 'Tandoori Paneer Quinoa Bowl', total: 269, status: 'Delivered', date: 'Yesterday', rating: 5 },
  { id: '#FP-8912', restId: 'r5', restaurant: 'Punjab Grill Express', item: 'Smoky Paneer Tikka Masala', total: 239, status: 'Delivered', date: '22 Dec', rating: 4 },
]

export const SA_PLANNER_OPTIONS = [
  [
    { slot: 'Breakfast', name: 'Masala Chai & Bun Maska', kcal: 320, pro: 9, cost: 129 },
    { slot: 'Lunch', name: 'Tandoori Paneer Quinoa Bowl', kcal: 480, pro: 38, cost: 269 },
    { slot: 'Snack', name: 'Darjeeling Veg Momos', kcal: 290, pro: 12, cost: 120 },
    { slot: 'Dinner', name: 'Smoky Paneer Tikka Masala', kcal: 510, pro: 26, cost: 239 },
  ],
  [
    { slot: 'Breakfast', name: 'Mediterranean Chickpea Bowl', kcal: 340, pro: 16, cost: 180 },
    { slot: 'Lunch', name: 'Hyderabadi Dum Biryani', kcal: 560, pro: 28, cost: 249 },
    { slot: 'Snack', name: 'Belgian Choco Lava Cake', kcal: 310, pro: 5, cost: 129 },
    { slot: 'Dinner', name: 'Dal Makhani & Roti', kcal: 490, pro: 22, cost: 229 },
  ],
]

export const SA_UPSELLS = [
  { id: 'u1', name: 'Cold Coffee', price: 99, img: img('photo-1461023058943-07fcbe16d735', 150) },
  { id: 'u2', name: 'Gulab Jamun', price: 79, img: img('photo-1551024601-bec78aea704b', 150) },
]

export const SA_AI_MODES = {
  under250: 'AI selected top-rated meals priced ₹250 or less.',
  protein: 'AI filtered high-protein dishes (24g+ protein per meal).',
  latenight: 'AI picked comforting late-night favorites open now.',
  pureveg: 'AI filtered 100% Pure Veg restaurants near you.',
}

export const SA_LOCATIONS = [
  'Sohna Road, Gurugram',
  'Sector 49, Gurugram',
  'CyberHub, DLF Phase 2',
  'KRMU Campus, Sohna',
]
