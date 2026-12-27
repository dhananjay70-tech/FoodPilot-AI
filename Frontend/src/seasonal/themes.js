// Look of each theme. Accents carry white text, so keep them dark enough to
// read. `decor` picks the decoration; `glyphs` are what it draws.

export const THEMES = {
  default: {
    label: 'FoodPilot', accent: '#d32f45', accent2: '#be123c', highlight: '#ff9aa4',
    tint: '#fff5f6', shade: '22, 16, 18', decor: 'none', glyphs: [],
    headline: ['Discover food you’ll ', 'love', '.'],
  },
  christmas: {
    label: 'Christmas', accent: '#b91c1c', accent2: '#166534', highlight: '#fcd34d',
    tint: '#fef6ee', shade: '8, 40, 24', decor: 'snow', glyphs: ['❄', '❅', '•'],
    ornaments: '🎄 🎁 ⭐ 🎄', headline: ['A warm, tasty ', 'Christmas', '.'],
  },
  'new-year': {
    label: 'New Year', accent: '#92400e', accent2: '#1e1b4b', highlight: '#fcd34d',
    tint: '#fbf7ec', shade: '10, 10, 35', decor: 'rise', glyphs: ['✦', '✧', '•'],
    ornaments: '✨ 🎉 🥂 ✨', headline: ['Start the year with something ', 'delicious', '.'],
  },
  diwali: {
    label: 'Diwali', accent: '#c2410c', accent2: '#5b21b6', highlight: '#fcd34d',
    tint: '#fff8eb', shade: '38, 10, 60', decor: 'rise', glyphs: ['✦', '•'],
    ornaments: '🪔 🪔 🪔 🪔 🪔', headline: ['Light up your ', 'festive table', '.'],
  },
  holi: {
    label: 'Holi', accent: '#be185d', accent2: '#6d28d9', highlight: '#fde047',
    tint: '#fdf4ff', shade: '50, 10, 60', decor: 'colors', glyphs: ['●'],
    ornaments: '🌸 🎨 🌼', headline: ['Add more ', 'colour', ' to your plate.'],
  },
  sankranti: {
    label: 'Sankranti / Pongal', accent: '#b45309', accent2: '#15803d', highlight: '#fde047',
    tint: '#fffbeb', shade: '45, 28, 4', decor: 'fall', glyphs: ['✿'],
    ornaments: '🌾 🪁 🌾', headline: ['Celebrate the ', 'harvest', '.'],
  },
  national: {
    label: 'Republic / Independence Day', accent: '#c2410c', accent2: '#166534', highlight: '#fed7aa',
    tint: '#f7faf7', shade: '10, 24, 50', decor: 'none', glyphs: [],
    ornaments: '🇮🇳', headline: ['Flavours from across ', 'India', '.'],
  },
  eid: {
    label: 'Eid', accent: '#047857', accent2: '#134e4a', highlight: '#fde68a',
    tint: '#f0fdf7', shade: '4, 40, 34', decor: 'rise', glyphs: ['✦', '☾'],
    ornaments: '🌙 ✨', headline: ['Share the ', 'feast', '.'],
  },
  rakhi: {
    label: 'Raksha Bandhan', accent: '#be123c', accent2: '#7c2d12', highlight: '#fda4af',
    tint: '#fff1f4', shade: '60, 10, 28', decor: 'fall', glyphs: ['✿'],
    ornaments: '🎀 🍬', headline: ['Something sweet to ', 'share', '.'],
  },
  janmashtami: {
    label: 'Janmashtami', accent: '#1d4ed8', accent2: '#3730a3', highlight: '#fde047',
    tint: '#f3f6ff', shade: '10, 18, 66', decor: 'fall', glyphs: ['✿', '•'],
    ornaments: '🦚 🪈', headline: ['A joyful ', 'Janmashtami', ' table.'],
  },
  ganesh: {
    label: 'Ganesh Chaturthi', accent: '#c2410c', accent2: '#9f1239', highlight: '#fcd34d',
    tint: '#fff6ed', shade: '56, 18, 8', decor: 'fall', glyphs: ['✿'],
    ornaments: '🌺 🌼 🌺', headline: ['Welcome the festival with ', 'good food', '.'],
  },
  onam: {
    label: 'Onam', accent: '#a16207', accent2: '#15803d', highlight: '#fde68a',
    tint: '#fdfbe9', shade: '22, 38, 8', decor: 'fall', glyphs: ['✿', '❀'],
    ornaments: '🌼 🛶 🌼', headline: ['Gather for a festive ', 'feast', '.'],
  },
  navratri: {
    label: 'Navratri / Dussehra', accent: '#b91c1c', accent2: '#86198f', highlight: '#fcd34d',
    tint: '#fff3f5', shade: '52, 6, 46', decor: 'rise', glyphs: ['✦', '•'],
    ornaments: '🪔 🌸 🪔', headline: ['Nine nights of ', 'celebration', '.'],
  },
}
