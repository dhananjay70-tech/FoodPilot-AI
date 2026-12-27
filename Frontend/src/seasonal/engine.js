// Which festival is running on a given day. Pure functions: no React, no
// restaurant or dish logic. Dates are calendar days in India.

export const TIMEZONE = 'Asia/Kolkata'

const dayFormat = new Intl.DateTimeFormat('en-CA', {
  timeZone: TIMEZONE, year: 'numeric', month: '2-digit', day: '2-digit',
})

// "2026-12-27", whatever the visitor's own timezone is
export function indiaDateKey(now = new Date()) {
  return dayFormat.format(now)
}

function within(value, from, to) {
  // a window such as 12-27 .. 01-02 wraps over the year end
  return from <= to ? value >= from && value <= to : value >= from || value <= to
}

function runsOn(festival, dateKey) {
  const monthDay = dateKey.slice(5)
  return (festival.yearly || []).some(([from, to]) => within(monthDay, from, to))
    || (festival.dates || []).some(([from, to]) => dateKey >= from && dateKey <= to)
}

// The festival with the highest priority on that day, or null. A malformed
// entry is skipped, so a bad edit of the calendar cannot break the page.
export function activeFestival(calendar, dateKey) {
  let best = null
  for (const festival of calendar?.festivals || []) {
    try {
      if (runsOn(festival, dateKey) && (!best || (festival.priority || 0) > (best.priority || 0))) {
        best = festival
      }
    } catch { /* skip */ }
  }
  return best
}
