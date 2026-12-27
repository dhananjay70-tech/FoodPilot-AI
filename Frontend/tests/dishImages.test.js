import { test } from 'node:test'
import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import { baseDishName, CUISINE_PHOTO, dishPhoto } from '../src/lib/dishImages.js'
import { PHOTOS } from '../src/lib/dishPhotos.js'

const publicFile = (path) => new URL(`../public/${path}`, import.meta.url)
const dishes = JSON.parse(readFileSync(new URL('../../dataset/dishes.json', import.meta.url), 'utf-8'))
const names = new Set(dishes.map((d) => baseDishName(d.name)))

test('size variants share one photo', () => {
  assert.equal(baseDishName('Idli Sambar (Combo)'), 'Idli Sambar')
  assert.equal(dishPhoto('Idli Sambar (Large)').src, dishPhoto('Idli Sambar').src)
})

test('an unknown or missing name has no photo', () => {
  for (const name of ['Pizza', '', null, undefined, 'toString', 'constructor']) {
    assert.equal(dishPhoto(name), null)
  }
})

test('every listed photo is a dataset dish and its files exist', () => {
  for (const dish of Object.keys(PHOTOS)) {
    assert.ok(names.has(dish), `${dish} is not in the dataset`)
    for (const width of [320, 640]) {
      assert.ok(existsSync(publicFile(`images/dishes/${PHOTOS[dish]}-${width}.webp`)), `${dish} ${width}`)
    }
  }
})

test('every listed photo is credited', () => {
  const credits = readFileSync(publicFile('images/CREDITS.md'), 'utf-8')
  for (const dish of Object.keys(PHOTOS)) assert.ok(credits.includes(`**${dish}**`), dish)
})

test('hero photos exist', () => {
  for (const width of [800, 1600]) assert.ok(existsSync(publicFile(`images/hero-${width}.jpg`)), `${width}`)
})

test('each cuisine picture names a dataset dish', () => {
  for (const dish of Object.values(CUISINE_PHOTO)) assert.ok(names.has(dish), dish)
})
