import type { Trip } from '../lib/api'
import {
  explainChoice,
  formatDuration,
  formatMiles,
  formatTime,
  lower,
  summarizeRisk,
} from '../lib/format'
import type { Focus } from './RouteMap'
import { RouteStrip } from './RouteStrip'

interface Props {
  trip: Trip
  selected: number
  hour: number
  onSelect: (route: number) => void
  onFocus: (focus: Focus | null) => void
}

export function RouteList({ trip, selected, hour, onSelect, onFocus }: Props) {
  const { route: best, safe_to_travel: safe } = trip.recommendation
  const bestName = lower(trip.routes[best].name)
  const longest = Math.max(...trip.routes.map((r) => r.duration_hours))
  const hover = (checkpoint: number | null) =>
    onFocus(checkpoint === null ? null : { checkpoint, fly: false })
  return (
    <section aria-label="Routes">
      <div className={safe ? 'verdict' : 'verdict stop'} role="status">
        <h2>{safe ? `Go ${bestName}` : 'Do not leave at this time'}</h2>
        <p>
          {safe
            ? explainChoice(trip)
            : `Every route crosses no travel weather for this load. The one ${bestName} has the least. Try another departure time.`}
        </p>
      </div>
      <ul className="routes">
        {trip.routes.map((route, i) => (
          <li key={route.name} className={i === selected ? 'selected' : ''}>
            <button
              type="button"
              aria-pressed={i === selected}
              onClick={() => onSelect(i)}
            >
              <span className="route-name">
                {route.name}
                {i === best && safe && <em>Recommended</em>}
              </span>
              <span className="route-time">
                {formatDuration(route.duration_hours)}
              </span>
              <span className="route-detail">
                {formatMiles(route.distance_miles)}, arrive{' '}
                {formatTime(route.arrival, route.checkpoints.at(-1)!.timezone)}
              </span>
              <RouteStrip
                route={route}
                longestHours={longest}
                time={Date.parse(trip.departure) + hour * 3600_000}
                onHover={i === selected ? hover : undefined}
              />
              <span className="route-detail">
                {summarizeRisk(route)}. Average risk{' '}
                {route.average_risk.toFixed(2)} of 4.
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
