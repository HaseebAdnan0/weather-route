import type { LngLat, Route } from './api'

/** Miles driven at a moment, held at either end of the trip. */
export function truckMile(route: Route, time: number): number {
  const points = route.checkpoints
  const next = points.findIndex((c) => Date.parse(c.eta) > time)
  if (next === 0) return 0
  if (next === -1) return points[points.length - 1].mile

  const [before, after] = [points[next - 1], points[next]]
  const left = Date.parse(before.eta)
  const share = (time - left) / (Date.parse(after.eta) - left)
  return before.mile + share * (after.mile - before.mile)
}

/** Where the truck is at a moment. */
export function truckPosition(route: Route, time: number): LngLat {
  const points = route.checkpoints
  const mile = truckMile(route, time)
  const stretch =
    points.find((c) => mile <= c.covers_miles[1]) ?? points[points.length - 1]
  const [from, to] = stretch.covers_miles
  return alongLine(stretch.line, to > from ? (mile - from) / (to - from) : 0)
}

/** The point a share (0 to 1) of the way along a line. */
export function alongLine(line: LngLat[], share: number): LngLat {
  const lengths = line.slice(1).map((point, i) => distance(line[i], point))
  let left = share * lengths.reduce((sum, length) => sum + length, 0)
  for (let i = 0; i < lengths.length; i++) {
    if (left <= lengths[i] && lengths[i] > 0) {
      const t = left / lengths[i]
      const [a, b] = [line[i], line[i + 1]]
      return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]
    }
    left -= lengths[i]
  }
  return line[line.length - 1]
}

/** Flat distance in degrees of latitude. Fine between nearby points. */
function distance(a: LngLat, b: LngLat): number {
  const shrink = Math.cos((a[1] * Math.PI) / 180)
  return Math.hypot((b[0] - a[0]) * shrink, b[1] - a[1])
}
