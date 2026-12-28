import { test } from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import {
  baseDishName, CUISINE_DISHES, CUISINE_FALLBACK, CUISINE_PHOTO, cuisineOfDish, dishPhoto, restaurantCover,
} from '../src/lib/dishImages.js'
import { COVERS, PHOTOS } from '../src/lib/dishPhotos.js'

const publicFile = (path) => new URL(`../public/${path}`, import.meta.url)
const dishes = JSON.parse(readFileSync(new URL('../../dataset/dishes.json', import.meta.url), 'utf-8'))
const restaurants = JSON.parse(readFileSync(new URL('../../dataset/restaurants.json', import.meta.url), 'utf-8'))
const names = new Set(dishes.map((d) => baseDishName(d.name)))

test('size variants share one photo', () => {
  assert.equal(baseDishName('Idli Sambar (Combo)'), 'Idli Sambar')
  assert.equal(dishPhoto('Idli Sambar (Large)').src, dishPhoto('Idli Sambar').src)
  assert.equal(baseDishName('Veg Thali (Coastal) (Special)'), 'Veg Thali')
})

test('an unknown or missing name has no photo', () => {
  for (const name of ['Pizza', '', null, undefined, 'toString', 'constructor']) {
    assert.equal(dishPhoto(name), null)
  }
})

const ALL = { ...PHOTOS, ...COVERS }

test('every listed photo is a dataset dish and its files exist', () => {
  for (const dish of Object.keys(PHOTOS)) assert.ok(names.has(dish), `${dish} is not in the dataset`)
  for (const dish of Object.keys(ALL)) {
    for (const width of [320, 640]) {
      const file = publicFile(`images/dishes/${ALL[dish]}-${width}.webp`)
      assert.ok(existsSync(file) && statSync(file).size > 0, `${dish} ${width}`)
      const head = readFileSync(file).subarray(0, 12).toString('latin1')
      assert.match(head, /^RIFF[^]{4}WEBP$/, `${dish} ${width} is not a WebP image`)
    }
  }
})

test('every listed photo is credited', () => {
  const credits = readFileSync(publicFile('images/CREDITS.md'), 'utf-8')
  for (const dish of Object.keys(ALL)) assert.ok(credits.includes(`**${dish}**`), dish)
})

test('every dataset dish has a photo', () => {
  assert.deepEqual([...names].filter((name) => !dishPhoto(name)), [])
})

test('every dish belongs to the cuisine of the restaurants that serve it', () => {
  const cuisineOf = new Map(restaurants.map((r) => [r.id, r.cuisine]))
  for (const d of dishes) assert.equal(cuisineOfDish(d.name), cuisineOf.get(d.restaurant_id), d.name)
  for (const dish of Object.values(CUISINE_DISHES).flat()) assert.ok(names.has(dish), dish)
})

test('each restaurant cover fits its dataset cuisine, with a different fallback', () => {
  for (const r of restaurants) {
    const cover = restaurantCover({ source_id: r.id, cuisine: r.cuisine })
    const menu = new Set(dishes.filter((d) => d.restaurant_id === r.id).map((d) => baseDishName(d.name)))
    assert.ok(dishPhoto(cover.name) && dishPhoto(cover.fallbackName), r.id)
    // a dish from its own menu, or a seafood platter for a seafood restaurant
    const platter = r.cuisine === 'Seafood' && Object.hasOwn(COVERS, cover.name)
    assert.ok(platter || menu.has(cover.name), `${r.id} does not serve ${cover.name}`)
    assert.notEqual(cover.name, cover.fallbackName, r.id)
  }
})

test('the cover follows the dataset cuisine, not the restaurant name', () => {
  const r = restaurants.find((x) => x.name === 'Biryani Express 31')
  assert.equal(r.cuisine, 'Desserts')
  const cover = restaurantCover({ source_id: r.id, name: r.name, cuisine: r.cuisine })
  assert.ok(CUISINE_DISHES.Desserts.includes(cover.name), cover.name)
})

test('covers differ between restaurants of one cuisine and do not change', () => {
  for (const cuisine of Object.keys(CUISINE_DISHES)) {
    const covers = restaurants.filter((r) => r.cuisine === cuisine)
      .map((r) => restaurantCover({ source_id: r.id, cuisine }).name)
    assert.ok(new Set(covers).size >= 3, `${cuisine}: ${new Set(covers).size}`)
  }
  const r = { source_id: 'R016', cuisine: 'Seafood' }
  assert.deepEqual(restaurantCover(r), restaurantCover({ ...r }))
  assert.equal(restaurantCover({ cuisine: 'Unknown' }).name, 'Unknown')
})

test('hero photos exist', () => {
  for (const width of [800, 1600]) assert.ok(existsSync(publicFile(`images/hero-${width}.jpg`)), `${width}`)
})


test('every cuisine has a photo and a different fallback photo', () => {
  for (const cuisine of new Set(restaurants.map((r) => r.cuisine))) {
    const main = dishPhoto(CUISINE_PHOTO[cuisine])
    const fallback = dishPhoto(CUISINE_FALLBACK[cuisine])
    assert.ok(main && fallback, cuisine)
    assert.notEqual(main.src, fallback.src, cuisine)
  }
})

// a hand-typed address on another site can stop existing without anyone noticing
test('no picture is loaded from a stock photo site', () => {
  const src = new URL('../src/', import.meta.url)
  for (const file of readdirSync(src, { recursive: true }).filter((f) => /\.(jsx?|css)$/.test(f))) {
    const text = readFileSync(new URL(file.replaceAll('\\', '/'), src), 'utf-8')
    assert.doesNotMatch(text, /unsplash|pexels|pixabay|picsum|loremflickr|placeholder\.com/i, file)
  }
})
