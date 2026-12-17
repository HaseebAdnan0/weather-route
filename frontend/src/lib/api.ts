/** Types and calls for the Django API. */

export type Risk = 'low' | 'moderate' | 'high' | 'severe' | 'no_travel'
export type Condition = 'wind' | 'rain' | 'snow'
export type LngLat = [number, number]

export interface TripRequest {
  origin: string
  destination: string
  /** Clock time at the origin, such as 2026-12-18T06:00. */
  departure: string
  load_lb: number
  interval_miles: number
}

export interface Checkpoint {
  mile: number
  /** The stretch of road this checkpoint speaks for. */
  covers_miles: [number, number]
  lng_lat: LngLat
  eta: string
  timezone: string
  wind_mph: number
  gust_mph: number
  rain_in_hr: number
  snow_in_hr: number
  risk: Risk
  cause: Condition | null
  line: LngLat[]
}

export interface Route {
  name: string
  distance_miles: number
  duration_hours: number
  arrival: string
  worst_risk: Risk
  average_risk: number
  miles_by_risk: Record<Risk, number>
  checkpoints: Checkpoint[]
}

export interface Band {
  start: number
  risk: Risk
}

export interface Trip {
  origin: { label: string; lng_lat: LngLat }
  destination: { label: string; lng_lat: LngLat }
  departure: string
  timezone: string
  recommendation: {
    route: number
    decided_by: string | null
    safe_to_travel: boolean
  }
  limits: Record<Condition, Band[]>
  routes: Route[]
}

export interface Grid {
  west: number
  south: number
  step: number
  columns: number
  rows: number
  /** row * columns + column, row 0 in the south. */
  cells: number[]
}

/** Each weather list is [hour][cell]. */
export interface Heatmap extends Record<Condition, number[][]> {
  grid: Grid
}

export const planTrip = (trip: TripRequest, signal: AbortSignal) =>
  post<Trip>('trips', trip, signal)

export const fetchHeatmap = (
  trip: TripRequest,
  start: string,
  signal: AbortSignal,
) =>
  post<Heatmap>(
    'heatmap',
    { origin: trip.origin, destination: trip.destination, start },
    signal,
  )

export async function suggestPlaces(text: string, signal: AbortSignal) {
  const response = await fetch(
    `/api/v1/places/?q=${encodeURIComponent(text)}`,
    { signal },
  )
  if (!response.ok) return []
  return ((await response.json()) as { results: string[] }).results
}

async function post<T>(
  path: string,
  body: object,
  signal: AbortSignal,
): Promise<T> {
  const response = await fetch(`/api/v1/${path}/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(errorMessage(response.status, data))
  return data as T
}

function errorMessage(status: number, data: Record<string, unknown>): string {
  if (typeof data.error === 'string') return data.error
  if (status === 429) return 'Too many trips at once. Wait a minute.'
  if (status === 400) return 'Check the trip details, then try again.'
  return 'The server did not respond. Try again.'
}
