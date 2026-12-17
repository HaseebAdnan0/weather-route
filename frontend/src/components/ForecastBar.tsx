import { useEffect, useState } from 'react'
import type { Trip } from '../lib/api'
import { formatTime } from '../lib/format'
import { RISK_COLOR, RISK_LABEL, RISKS } from '../lib/risk'
import type { HeatmapLayer } from '../map/heatmapPainter'
import type { Status } from '../usePlanner'
import { Segments } from './Segments'

const HOURS = 48
const HOURS_PER_SECOND = 4
const LAYERS: [HeatmapLayer, string][] = [
  ['risk', 'Overall risk'],
  ['wind', 'Wind'],
  ['rain', 'Rain'],
  ['snow', 'Snow'],
]
const UNIT = { wind: 'mph', rain: 'in/hr', snow: 'in/hr' }

interface Props {
  trip: Trip
  status: Status
  error: string
  hour: number
  layer: HeatmapLayer
  onHour: (hour: number) => void
  onLayer: (layer: HeatmapLayer) => void
  onRetry: () => void
}

/** Time slider, layer switch and legend for the heatmap. */
export function ForecastBar(props: Props) {
  const { trip, status, error, hour, layer, onHour, onLayer, onRetry } = props
  return (
    <div className="forecast">
      <div className="forecast-top">
        <Segments
          name="layer"
          legend="Heatmap shows"
          hideLegend
          options={LAYERS}
          value={layer}
          onChange={onLayer}
        />
        <Legend limits={trip.limits} layer={layer} />
      </div>
      {status === 'error' ? (
        <p className="forecast-message" role="alert">
          {error}{' '}
          <button type="button" onClick={onRetry}>
            Load the heatmap
          </button>
        </p>
      ) : (
        <Timeline trip={trip} ready={status === 'ready'} {...{ hour, onHour }} />
      )}
    </div>
  )
}

interface TimelineProps {
  trip: Trip
  ready: boolean
  hour: number
  onHour: (hour: number) => void
}

function Timeline({ trip, ready, hour, onHour }: TimelineProps) {
  const [playing, setPlaying] = useState(false)

  useEffect(() => {
    if (!playing) return
    const started = performance.now()
    const from = hour < HOURS ? hour : 0
    let frame = requestAnimationFrame(function step(now) {
      const elapsed = (Math.max(now - started, 0) / 1000) * HOURS_PER_SECOND
      onHour(Math.min(from + elapsed, HOURS))
      if (from + elapsed < HOURS) frame = requestAnimationFrame(step)
      else setPlaying(false)
    })
    return () => cancelAnimationFrame(frame)
    // `hour` is only the starting point; the loop drives it from there.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [playing, onHour])

  const time = formatTime(
    Date.parse(trip.departure) + hour * 3600_000,
    trip.timezone,
  )
  return (
    <div className="timeline">
      <button
        type="button"
        className="play"
        aria-label={playing ? 'Pause the forecast' : 'Play the forecast'}
        disabled={!ready}
        onClick={() => setPlaying(!playing)}
      >
        <svg viewBox="0 0 16 16" aria-hidden="true">
          <path d={playing ? 'M4 3h3v10H4zM9 3h3v10H9z' : 'M4 2l10 6-10 6z'} />
        </svg>
      </button>
      <div className="slider">
        <input
          type="range"
          min={0}
          max={HOURS}
          step="any"
          value={hour}
          aria-label="Hours after departure"
          aria-valuetext={time}
          onChange={(event) => {
            setPlaying(false)
            onHour(Number(event.target.value))
          }}
          onKeyDown={(event) => {
            const move = { ArrowRight: 1, ArrowLeft: -1 }[event.key]
            if (!move) return
            event.preventDefault()
            setPlaying(false)
            onHour(Math.min(Math.max(Math.round(hour) + move, 0), HOURS))
          }}
        />
        <div className="ticks" aria-hidden="true">
          {[0, 12, 24, 36, 48].map((h) => (
            <span key={h}>{h} h</span>
          ))}
        </div>
      </div>
      <output>
        <strong>+{Math.floor(hour)} h</strong>
        {ready ? time : 'Loading the forecast'}
      </output>
    </div>
  )
}

/** The exact limits behind each color, for the chosen layer and load. */
function Legend({
  limits,
  layer,
}: {
  limits: Trip['limits']
  layer: HeatmapLayer
}) {
  const bands =
    layer === 'risk'
      ? RISKS.map((risk) => ({ risk, start: 0 }))
      : // A heavy load has two bands at one level; the first one sets it.
        limits[layer].filter((b, i, all) => b.risk !== all[i - 1]?.risk)
  return (
    <ul className="legend" aria-label="Heatmap colors">
      {bands.map(({ risk, start }) => (
        <li key={risk}>
          <i style={{ background: RISK_COLOR[risk] }} />
          {RISK_LABEL[risk]}
          {start > 0 && <small>{start}+</small>}
        </li>
      ))}
      {layer !== 'risk' && <li className="unit">{UNIT[layer]}</li>}
    </ul>
  )
}
