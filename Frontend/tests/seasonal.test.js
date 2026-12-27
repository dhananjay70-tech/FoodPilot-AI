import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { activeFestival, indiaDateKey } from '../src/seasonal/engine.js'
import { THEMES } from '../src/seasonal/themes.js'

const calendar = JSON.parse(readFileSync(new URL('../public/festival-calendar.json', import.meta.url), 'utf-8'))
const on = (day) => activeFestival(calendar, day)?.id ?? null

test('the day is the one in India, not the UTC one', () => {
  assert.equal(indiaDateKey(new Date('2026-12-31T19:00:00Z')), '2027-01-01')
  assert.equal(indiaDateKey(new Date('2026-12-31T18:00:00Z')), '2026-12-31')
})

test('festivals by date, including the window over New Year', () => {
  assert.equal(on('2026-12-25'), 'christmas')
  assert.equal(on('2026-12-27'), 'new-year')
  assert.equal(on('2027-01-02'), 'new-year')
  assert.equal(on('2027-01-03'), null)
  assert.equal(on('2027-03-22'), 'holi')
  assert.equal(on('2027-10-29'), 'diwali')
})

test('a floating festival does not repeat on the same day next year', () => {
  assert.equal(on('2028-10-29'), null)
})

test('the higher priority wins when windows overlap', () => {
  assert.equal(on('2027-08-15'), 'raksha-bandhan')
})

test('a missing or broken calendar falls back to no festival', () => {
  assert.equal(activeFestival(null, '2027-01-01'), null)
  assert.equal(activeFestival({ festivals: [{ id: 'bad', yearly: 5 }] }, '2027-01-01'), null)
})

test('every calendar entry uses a known theme and well formed dates', () => {
  for (const f of calendar.festivals) {
    assert.ok(THEMES[f.theme], f.id)
    for (const [from, to] of f.yearly ?? []) for (const d of [from, to]) assert.match(d, /^\d\d-\d\d$/)
    for (const [from, to] of f.dates ?? []) {
      for (const d of [from, to]) assert.match(d, /^\d{4}-\d\d-\d\d$/)
      assert.ok(from <= to, f.id)
    }
  }
})
