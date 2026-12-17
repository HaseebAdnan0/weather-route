import type { Route } from '../lib/api'
import { RISK_COLOR, RISK_LABEL } from '../lib/risk'
import { truckMile } from '../lib/truck'

interface Props {
  route: Route
  /** Longest drive of all routes, so every strip shares one time scale. */
  longestHours: number
  /** The moment on the forecast slider. */
  time: number
  onHover?: (checkpoint: number | null) => void
}

/** The drive as a strip of road, colored by the weather met on the way. */
export function RouteStrip({ route, longestHours, time, onHover }: Props) {
  const driven = truckMile(route, time) / route.distance_miles
  return (
    <span
      className="strip"
      style={{ width: `${(route.duration_hours / longestHours) * 100}%` }}
      role="img"
      aria-label={`Worst weather: ${RISK_LABEL[route.worst_risk]}`}
      onPointerLeave={() => onHover?.(null)}
    >
      {route.checkpoints.map(({ covers_miles: [from, to], risk }, i) => (
        <span
          key={from}
          style={{ flexGrow: to - from, background: RISK_COLOR[risk] }}
          onPointerEnter={() => onHover?.(i)}
        />
      ))}
      <i style={{ left: `${driven * 100}%` }} />
    </span>
  )
}
