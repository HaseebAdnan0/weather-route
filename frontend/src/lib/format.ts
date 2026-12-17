import type { Route, Trip } from './api'
import { RISK_LABEL } from './risk'

export function formatDuration(hours: number): string {
  const minutes = Math.round(hours * 60)
  const h = Math.floor(minutes / 60)
  return h ? `${h} h ${minutes % 60} min` : `${minutes} min`
}

/** "Fri 6:00 AM CST", on the clock of the place itself. */
export function formatTime(
  time: string | number,
  timeZone: string,
  withZone = true,
): string {
  const format = new Intl.DateTimeFormat('en-US', {
    weekday: 'short',
    hour: 'numeric',
    minute: '2-digit',
    timeZone,
    timeZoneName: withZone ? 'short' : undefined,
  })
  return format.format(new Date(time)).replace(',', '')
}

export const formatMiles = (miles: number) =>
  `${Math.round(miles).toLocaleString('en-US')} mi`

const FEWEST: Record<string, string> = {
  no_travel_miles: 'fewer no travel miles',
  severe_miles: 'fewer severe miles',
  high_miles: 'fewer high risk miles',
  average_risk: 'calmer weather overall',
}

/** Why the recommended route beats the fastest of the others. */
export function explainChoice(trip: Trip): string {
  const { route, decided_by } = trip.recommendation
  const best = trip.routes[route]
  const others = trip.routes.filter((_, i) => i !== route)
  if (!others.length) return 'No other sensible road links these places.'
  const reason = FEWEST[decided_by ?? '']
  if (!reason) return 'Weather risk is even, so the shortest drive wins.'
  const fastest = others.reduce(quicker)
  const extra = best.duration_hours - fastest.duration_hours
  return extra > 1 / 60
    ? `It takes ${formatDuration(extra)} longer than ${lower(fastest.name)}, with ${reason}.`
    : `It is the fastest route, with ${reason} than ${lower(fastest.name)}.`
}

const quicker = (a: Route, b: Route) =>
  b.duration_hours < a.duration_hours ? b : a

/** "Via Reno, NV" to "via Reno, NV", for use inside a sentence. */
export const lower = (name: string) => name[0].toLowerCase() + name.slice(1)

/** "120 mi high, 40 mi severe", or a plain line when all is calm. */
export function summarizeRisk(route: Route): string {
  const parts = (['moderate', 'high', 'severe', 'no_travel'] as const)
    .filter((risk) => route.miles_by_risk[risk] >= 0.5)
    .map(
      (risk) =>
        `${formatMiles(route.miles_by_risk[risk])} ${RISK_LABEL[risk].toLowerCase()}`,
    )
  return parts.length ? parts.join(', ') : 'Low risk all the way'
}

/** A date in the form a datetime-local input takes. */
export function daysAhead(days: number, now = new Date()): string {
  const day = new Date(now)
  day.setDate(day.getDate() + days)
  return toDateInput(day)
}

function toDateInput(day: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}`
}
