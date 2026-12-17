import { memo } from 'react'
import type { Route } from '../lib/api'
import { formatTime, lower } from '../lib/format'
import { RISK_LABEL } from '../lib/risk'

interface Props {
  route: Route
  onSelect: (checkpoint: number) => void
}

/** Memoized: the slider re-renders its parent many times a second. */
export const CheckpointTable = memo(function CheckpointTable({
  route,
  onSelect,
}: Props) {
  return (
    <section className="checkpoints">
      <h3>Checkpoints {lower(route.name)}</h3>
      <table>
        <thead>
          <tr>
            <th scope="col">Mile</th>
            <th scope="col">Arrive</th>
            <th scope="col">Wind</th>
            <th scope="col">Rain</th>
            <th scope="col">Snow</th>
            <th scope="col">Risk</th>
          </tr>
        </thead>
        <tbody>
          {route.checkpoints.map((c, i) => (
            <tr key={c.mile} onClick={() => onSelect(i)}>
              <td>
                <button type="button" title="Show on the map">
                  {Math.round(c.mile)}
                </button>
              </td>
              <td>{formatTime(c.eta, c.timezone, false)}</td>
              <td>{Math.round(c.wind_mph)}</td>
              <td>{c.rain_in_hr.toFixed(2)}</td>
              <td>{c.snow_in_hr.toFixed(2)}</td>
              <td>
                <span className={`chip ${c.risk}`}>{RISK_LABEL[c.risk]}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="note">
        Wind in mph, rain and snow in inches per hour. Times are local to each
        place.
      </p>
    </section>
  )
})
