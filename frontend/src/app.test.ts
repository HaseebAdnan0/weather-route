import { expect, test } from 'vitest'
import type { Band, Heatmap, Route, Trip } from './lib/api'
import { blendWeights, cellLevels } from './map/heatmapPainter'
import { explainChoice, formatDuration, formatTime } from './lib/format'
import { severity } from './lib/risk'
import { truckPosition } from './lib/truck'

const WIND: Band[] = [
  { start: 0, risk: 'low' },
  { start: 25, risk: 'moderate' },
  { start: 35, risk: 'high' },
  { start: 45, risk: 'severe' },
  { start: 55, risk: 'no_travel' },
]
const CALM: Band[] = [{ start: 0, risk: 'low' }]
const LIMITS = { wind: WIND, rain: CALM, snow: CALM }

test('severity changes level exactly at each limit', () => {
  expect(severity(24.9, WIND)).toBeLessThan(1)
  expect(severity(25, WIND)).toBe(1)
  expect(severity(40, WIND)).toBe(2.5)
  expect(severity(90, WIND)).toBe(4)
})

test('a heavy load jumps straight over a level', () => {
  const heavy: Band[] = WIND.map((band) =>
    band.start === 45 ? { ...band, risk: 'no_travel' } : band,
  )
  expect(severity(46, heavy)).toBeGreaterThanOrEqual(4)
})

const grid = { west: -100, south: 40, step: 1, columns: 3, rows: 3 }
const everyCell = [0, 1, 2, 3, 4, 5, 6, 7, 8]

test('heatmap blends between two hours', () => {
  const heatmap: Heatmap = {
    grid: { ...grid, cells: [4] },
    wind: [[25], [45]],
    rain: [[0], [0]],
    snow: [[0], [0]],
  }
  expect(cellLevels(heatmap, LIMITS, 0.5, 'risk')[0]).toBe(2)
  expect(cellLevels(heatmap, LIMITS, 1, 'wind')[0]).toBe(3)
  expect(cellLevels(heatmap, LIMITS, 1, 'rain')[0]).toBe(0)
})

test('every pixel gets full weight inside the grid', () => {
  const { weights } = blendWeights({ ...grid, cells: everyCell }, 8, 8)
  for (let p = 0; p < 64; p++) {
    const sum = weights.slice(p * 4, p * 4 + 4).reduce((a, b) => a + b, 0)
    expect(sum).toBeCloseTo(1)
  }
})

test('the heatmap fades to nothing away from the corridor', () => {
  const { coverage } = blendWeights({ ...grid, cells: [0] }, 8, 8)
  expect(coverage[7]).toBe(0) // north east
  expect(coverage[56]).toBeGreaterThan(0.7) // south west
})

test('the top of the image is the north of the grid', () => {
  const { cells } = blendWeights({ ...grid, cells: everyCell }, 8, 8)
  expect(Math.max(...cells.slice(0, 4))).toBeGreaterThanOrEqual(6)
})

const route = (name: string, duration_hours: number) =>
  ({ name, duration_hours }) as Route

const checkpoint = (mile: number, covers: [number, number], eta: string) => ({
  mile,
  covers_miles: covers,
  eta,
  lng_lat: [mile / 10, 0],
  line: [
    [covers[0] / 10, 0],
    [covers[1] / 10, 0],
  ],
})

test('the truck moves along the road between checkpoints', () => {
  const trip = {
    checkpoints: [
      checkpoint(0, [0, 50], '2026-12-18T06:00Z'),
      checkpoint(100, [50, 100], '2026-12-18T08:00Z'),
    ],
  } as Route
  const at = (time: string) => truckPosition(trip, Date.parse(time))[0]
  expect(at('2026-12-18T05:00Z')).toBe(0)
  expect(at('2026-12-18T06:30Z')).toBeCloseTo(2.5)
  expect(at('2026-12-18T07:30Z')).toBeCloseTo(7.5)
  expect(at('2026-12-19T00:00Z')).toBe(10)
})

test('explains a slower choice against the fastest route', () => {
  const trip = {
    routes: [route('Via Reno, NV', 8), route('Via Elko, NV', 8.5)],
    recommendation: { route: 1, decided_by: 'severe_miles' },
  } as Trip
  expect(explainChoice(trip)).toBe(
    'It takes 30 min longer than via Reno, NV, with fewer severe miles.',
  )
})

test('formats times on the clock of the place', () => {
  expect(formatTime('2026-12-18T12:00Z', 'America/Denver')).toBe(
    'Fri 5:00 AM MST',
  )
  expect(formatDuration(1.999)).toBe('2 h 0 min')
})
