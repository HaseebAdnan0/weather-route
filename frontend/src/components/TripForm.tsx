import { useState } from 'react'
import type { TripRequest } from '../lib/api'
import { daysAhead } from '../lib/format'
import { PlaceInput } from './PlaceInput'
import { Segments } from './Segments'

const INTERVALS: [number, string][] = [
  [10, '10 mi'],
  [25, '25 mi'],
  [50, '50 mi'],
]
const MAX_DAYS_AHEAD = 7

interface Props {
  loading: boolean
  onSubmit: (trip: TripRequest) => void
}

export function TripForm({ loading, onSubmit }: Props) {
  const [lastDay] = useState(() => daysAhead(MAX_DAYS_AHEAD))
  const [trip, setTrip] = useState(() => ({
    origin: 'Great Falls, MT',
    destination: 'Kalispell, MT',
    departure: `${daysAhead(1)}T06:00`,
    load: '42000',
    interval_miles: 25,
  }))
  const set = (changes: Partial<typeof trip>) =>
    setTrip((current) => ({ ...current, ...changes }))

  return (
    <form
      className="trip-form"
      onSubmit={(event) => {
        event.preventDefault()
        const { load, ...rest } = trip
        onSubmit({ ...rest, load_lb: Number(load) })
      }}
    >
      <PlaceInput
        label="From"
        value={trip.origin}
        onChange={(origin) => set({ origin })}
      />
      <PlaceInput
        label="To"
        value={trip.destination}
        onChange={(destination) => set({ destination })}
      />
      <div className="field">
        <label htmlFor="departure">Leave (origin time)</label>
        <input
          id="departure"
          type="datetime-local"
          required
          max={`${lastDay}T23:59`}
          value={trip.departure}
          onChange={(event) => set({ departure: event.target.value })}
        />
      </div>
      <div className="field">
        <label htmlFor="load">Load weight (lb)</label>
        <input
          id="load"
          type="number"
          required
          min={0}
          max={80000}
          value={trip.load}
          onChange={(event) => set({ load: event.target.value })}
        />
      </div>
      <Segments
        name="interval"
        legend="Check the weather every"
        options={INTERVALS}
        value={trip.interval_miles}
        onChange={(interval_miles) => set({ interval_miles })}
      />
      <button type="submit" className="primary" disabled={loading}>
        {loading ? 'Comparing routes' : 'Compare routes'}
      </button>
    </form>
  )
}
