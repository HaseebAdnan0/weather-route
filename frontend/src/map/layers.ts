import type { ExpressionSpecification, Map } from 'maplibre-gl'
import type { Trip } from '../lib/api'
import { RISK_COLOR, RISKS } from '../lib/risk'

const RISK_PAINT = [
  'match',
  ['get', 'risk'],
  ...RISKS.flatMap((risk) => [risk, RISK_COLOR[risk]]),
  '#888888',
] as unknown as ExpressionSpecification

// Long trips have hundreds of checkpoints, enough to hide the route.
const DOTS_WHEN_ZOOMED_OUT = 40
const ZOOM_FOR_ALL_DOTS = 7

const whenSelected = <T extends string | number>(
  yes: T,
  no: T,
): ExpressionSpecification => ['case', ['get', 'selected'], yes, no]

/** One line per checkpoint stretch, so each carries its own risk. */
export function routeFeatures(
  trip: Trip | null,
  selected: number,
): GeoJSON.FeatureCollection {
  return {
    type: 'FeatureCollection',
    features: (trip?.routes ?? []).flatMap((route, i) =>
      route.checkpoints.map(({ risk, line }) => ({
        type: 'Feature' as const,
        properties: { route: i, risk, selected: i === selected },
        geometry: { type: 'LineString' as const, coordinates: line },
      })),
    ),
  }
}

export function checkpointFeatures(
  trip: Trip | null,
  selected: number,
): GeoJSON.FeatureCollection {
  const checkpoints = trip?.routes[selected].checkpoints ?? []
  const step = Math.ceil(checkpoints.length / DOTS_WHEN_ZOOMED_OUT)
  return {
    type: 'FeatureCollection',
    features: checkpoints.map((c, index) => ({
      type: 'Feature' as const,
      properties: { index, major: index % step === 0 },
      geometry: { type: 'Point' as const, coordinates: c.lng_lat },
    })),
  }
}

/** Empty sources and their layers. Data arrives with each trip. */
export function addTripLayers(map: Map) {
  const line = { 'line-cap': 'round', 'line-join': 'round' } as const
  const sort = { 'line-sort-key': whenSelected(1, 0) }
  map.addSource('routes', { type: 'geojson', data: routeFeatures(null, 0) })
  map.addSource('checkpoints', {
    type: 'geojson',
    data: checkpointFeatures(null, 0),
  })
  map.addLayer({
    id: 'route-casing',
    type: 'line',
    source: 'routes',
    layout: { ...line, ...sort },
    paint: {
      'line-color': whenSelected('#1b2430', '#ffffff'),
      'line-width': whenSelected(9, 6),
    },
  })
  map.addLayer({
    id: 'route-line',
    type: 'line',
    source: 'routes',
    layout: { ...line, ...sort },
    paint: {
      'line-color': RISK_PAINT,
      'line-width': whenSelected(5, 3.5),
    },
  })
  // Wide and invisible, so thin lines are easy to tap.
  map.addLayer({
    id: 'route-hit',
    type: 'line',
    source: 'routes',
    layout: sort,
    paint: { 'line-width': 22, 'line-opacity': 0 },
  })
  map.addLayer({
    id: 'checkpoints',
    type: 'circle',
    source: 'checkpoints',
    filter: ['any', ['get', 'major'], ['>=', ['zoom'], ZOOM_FOR_ALL_DOTS]],
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, 2, 8, 6],
      'circle-color': '#ffffff',
      'circle-stroke-color': '#1b2430',
      'circle-stroke-width': 1.5,
    },
  })
}
