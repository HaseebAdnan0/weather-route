import { useCallback, useState } from 'react'
import { CheckpointTable } from './components/CheckpointTable'
import { ForecastBar } from './components/ForecastBar'
import { RouteList } from './components/RouteList'
import { RouteMap, type Focus } from './components/RouteMap'
import { TripForm } from './components/TripForm'
import type { TripRequest } from './lib/api'
import type { HeatmapLayer } from './map/heatmapPainter'
import { usePlanner } from './usePlanner'

export default function App() {
  const planner = usePlanner()
  const { trip, tripStatus } = planner
  // Null until the driver picks one; the recommended route shows first.
  const [picked, setPicked] = useState<number | null>(null)
  const [hour, setHour] = useState(0)
  const [layer, setLayer] = useState<HeatmapLayer>('risk')
  const [focus, setFocus] = useState<Focus | null>(null)
  const selected = picked ?? trip?.recommendation.route ?? 0

  const submit = (request: TripRequest) => {
    setPicked(null)
    setHour(0)
    setFocus(null)
    void planner.plan(request)
  }
  const selectRoute = useCallback((route: number) => {
    setPicked(route)
    setFocus(null)
  }, [])
  const flyTo = useCallback(
    (checkpoint: number) => setFocus({ checkpoint, fly: true }),
    [],
  )

  return (
    <div className="app">
      <aside className="panel">
        <h1>Fairweather</h1>
        <TripForm loading={tripStatus === 'loading'} onSubmit={submit} />
        {tripStatus === 'idle' && (
          <p className="hint">
            See three ways to drive it, and the weather your truck meets at
            each point on the road.
          </p>
        )}
        {tripStatus === 'loading' && (
          <p className="hint" role="status">
            Finding routes and reading the forecast for each arrival time.
          </p>
        )}
        {tripStatus === 'error' && (
          <p className="error" role="alert">
            {planner.tripError}
          </p>
        )}
        {trip && (
          <>
            <RouteList
              trip={trip}
              selected={selected}
              hour={hour}
              onSelect={selectRoute}
              onFocus={setFocus}
            />
            <CheckpointTable route={trip.routes[selected]} onSelect={flyTo} />
          </>
        )}
      </aside>
      <main className="stage">
        <RouteMap
          trip={trip}
          heatmap={planner.heatmap}
          selected={selected}
          hour={hour}
          layer={layer}
          focus={focus}
          onSelectRoute={selectRoute}
          onFocus={setFocus}
        />
        {trip && (
          <ForecastBar
            trip={trip}
            status={planner.heatmapStatus}
            error={planner.heatmapError}
            hour={hour}
            layer={layer}
            onHour={setHour}
            onLayer={setLayer}
            onRetry={planner.retryHeatmap}
          />
        )}
      </main>
    </div>
  )
}
