import { useEffect, useMemo, useRef, useState } from 'react'
import * as maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import type { Checkpoint, Heatmap, Trip } from '../lib/api'
import { formatTime } from '../lib/format'
import { RISK_LABEL } from '../lib/risk'
import { truckPosition } from '../lib/truck'
import { createPainter, type HeatmapLayer } from '../map/heatmapPainter'
import { addTripLayers, checkpointFeatures, routeFeatures } from '../map/layers'

maplibregl.setWorkerUrl(workerUrl)

const STYLE_URL = 'https://tiles.openfreemap.org/styles/positron'
const LOWER_48: [number, number, number, number] = [-125, 24.5, -66.5, 49.5]

export interface Focus {
  checkpoint: number
  /** Move the map there too. */
  fly: boolean
}

interface Props {
  trip: Trip | null
  heatmap: Heatmap | null
  selected: number
  hour: number
  layer: HeatmapLayer
  focus: Focus | null
  onSelectRoute: (route: number) => void
  onFocus: (focus: Focus | null) => void
}

export function RouteMap(props: Props) {
  const { trip, heatmap, selected, hour, layer, focus } = props
  const { onSelectRoute, onFocus } = props
  const container = useRef<HTMLDivElement>(null)
  const [map, setMap] = useState<maplibregl.Map | null>(null)

  useEffect(() => {
    const created = new maplibregl.Map({
      container: container.current!,
      style: STYLE_URL,
      bounds: LOWER_48,
      attributionControl: { compact: true },
      dragRotate: false,
    })
    created.addControl(
      new maplibregl.NavigationControl({ showCompass: false }),
      'top-right',
    )
    created.on('load', () => {
      addTripLayers(created)
      setMap(created)
    })
    return () => created.remove()
  }, [])

  // Clicks: a checkpoint wins over the route under it
  useEffect(() => {
    if (!map) return
    const layers = ['checkpoints', 'route-hit']
    const onClick = (event: maplibregl.MapMouseEvent) => {
      const [hit] = map.queryRenderedFeatures(event.point, { layers })
      if (!hit) onFocus(null)
      else if (hit.layer.id === 'route-hit') onSelectRoute(hit.properties.route)
      else onFocus({ checkpoint: hit.properties.index, fly: false })
    }
    const onMove = (event: maplibregl.MapMouseEvent) => {
      const hits = map.queryRenderedFeatures(event.point, { layers })
      map.getCanvas().style.cursor = hits.length ? 'pointer' : ''
    }
    map.on('click', onClick)
    map.on('mousemove', onMove)
    return () => {
      map.off('click', onClick)
      map.off('mousemove', onMove)
    }
  }, [map, onSelectRoute, onFocus])

  // Routes and checkpoints
  useEffect(() => {
    if (!map) return
    const set = (id: string, data: GeoJSON.FeatureCollection) =>
      map.getSource<maplibregl.GeoJSONSource>(id)?.setData(data)
    set('routes', routeFeatures(trip, selected))
    set('checkpoints', checkpointFeatures(trip, selected))
  }, [map, trip, selected])

  // Frame the trip and mark both ends
  useEffect(() => {
    if (!map || !trip) return
    const bounds = new maplibregl.LngLatBounds()
    for (const route of trip.routes)
      for (const { lng_lat } of route.checkpoints) bounds.extend(lng_lat)
    map.fitBounds(bounds, { padding: 60, duration: 900 })
    const ends = [trip.origin, trip.destination].map((place) => {
      const element = document.createElement('div')
      element.className = 'end-marker'
      element.textContent = place.label.split(',')[0]
      return new maplibregl.Marker({ element, anchor: 'bottom' })
        .setLngLat(place.lng_lat)
        .addTo(map)
    })
    return () => ends.forEach((marker) => marker.remove())
  }, [map, trip])

  // Heatmap: build once per trip, repaint per slider step
  const painter = useMemo(
    () => (trip && heatmap ? createPainter(heatmap, trip.limits) : null),
    [trip, heatmap],
  )
  useEffect(() => {
    if (!map || !painter) return
    map.addSource('heatmap', {
      type: 'canvas',
      canvas: painter.canvas,
      coordinates: painter.corners,
      animate: false,
    })
    const paint = { 'raster-fade-duration': 0 }
    map.addLayer(
      { id: 'heatmap', type: 'raster', source: 'heatmap', paint },
      'route-casing',
    )
    return () => {
      map.removeLayer('heatmap')
      map.removeSource('heatmap')
    }
  }, [map, painter])
  useEffect(() => {
    if (!map || !painter) return
    painter.paint(hour, layer)
    // Play then pause uploads the canvas once.
    const source = map.getSource<maplibregl.CanvasSource>('heatmap')
    source?.play()
    source?.pause()
  }, [map, painter, hour, layer])

  // Truck, at the slider's time
  const truck = useRef<maplibregl.Marker | null>(null)
  useEffect(() => {
    if (!map || !trip) return
    const element = document.createElement('div')
    element.className = 'truck-marker'
    const marker = new maplibregl.Marker({ element })
    marker.setLngLat(trip.origin.lng_lat).addTo(map)
    truck.current = marker
    return () => {
      marker.remove()
    }
  }, [map, trip])
  useEffect(() => {
    if (!trip) return
    const time = Date.parse(trip.departure) + hour * 3600_000
    truck.current?.setLngLat(truckPosition(trip.routes[selected], time))
  }, [map, trip, selected, hour])

  // Checkpoint details
  useEffect(() => {
    const checkpoint = focus && trip?.routes[selected].checkpoints[focus.checkpoint]
    if (!map || !checkpoint) return
    const popup = new maplibregl.Popup({
      closeButton: false,
      closeOnClick: false,
      offset: 10,
    })
    popup
      .setLngLat(checkpoint.lng_lat)
      .setDOMContent(popupContent(checkpoint))
      .addTo(map)
    if (focus.fly) {
      const zoom = Math.max(map.getZoom(), 8)
      map.flyTo({ center: checkpoint.lng_lat, zoom, duration: 700 })
    }
    return () => {
      popup.remove()
    }
  }, [map, trip, selected, focus])

  return <div ref={container} className="map" />
}

function popupContent(c: Checkpoint): HTMLElement {
  const box = document.createElement('div')
  const add = (tag: string, text: string, className = '') => {
    const line = document.createElement(tag)
    line.textContent = text
    line.className = className
    box.append(line)
  }
  const cause = c.cause ? ` (${c.cause})` : ''
  add('strong', `Mile ${Math.round(c.mile)}, ${formatTime(c.eta, c.timezone)}`)
  add('span', RISK_LABEL[c.risk] + cause, `chip ${c.risk}`)
  add('div', `Wind ${Math.round(c.wind_mph)} mph, gusts ${Math.round(c.gust_mph)}`)
  add(
    'div',
    `Rain ${c.rain_in_hr.toFixed(2)}, snow ${c.snow_in_hr.toFixed(2)} in/hr`,
  )
  return box
}
