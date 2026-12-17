import { useCallback, useRef, useState } from 'react'
import {
  fetchHeatmap,
  planTrip,
  type Heatmap,
  type Trip,
  type TripRequest,
} from './lib/api'

export type Status = 'idle' | 'loading' | 'ready' | 'error'

interface PlannerState {
  request: TripRequest | null
  trip: Trip | null
  tripStatus: Status
  tripError: string
  heatmap: Heatmap | null
  heatmapStatus: Status
  heatmapError: string
}

const EMPTY: PlannerState = {
  request: null,
  trip: null,
  tripStatus: 'idle',
  tripError: '',
  heatmap: null,
  heatmapStatus: 'idle',
  heatmapError: '',
}

/** Loads a trip, then its heatmap. A new trip cancels the one before. */
export function usePlanner() {
  const [state, setState] = useState(EMPTY)
  const active = useRef<AbortController | null>(null)

  const loadHeatmap = useCallback(
    async (request: TripRequest, trip: Trip, signal: AbortSignal) => {
      setState((s) => ({ ...s, heatmapStatus: 'loading', heatmapError: '' }))
      try {
        const heatmap = await fetchHeatmap(request, trip.departure, signal)
        if (signal.aborted) return
        setState((s) => ({ ...s, heatmap, heatmapStatus: 'ready' }))
      } catch (error) {
        if (signal.aborted) return
        const heatmapError = (error as Error).message
        setState((s) => ({ ...s, heatmapStatus: 'error', heatmapError }))
      }
    },
    [],
  )

  const plan = useCallback(
    async (request: TripRequest) => {
      active.current?.abort()
      const controller = new AbortController()
      active.current = controller
      setState({ ...EMPTY, request, tripStatus: 'loading' })
      try {
        const trip = await planTrip(request, controller.signal)
        if (controller.signal.aborted) return
        setState((s) => ({ ...s, trip, tripStatus: 'ready' }))
        await loadHeatmap(request, trip, controller.signal)
      } catch (error) {
        if (controller.signal.aborted) return
        const tripError = (error as Error).message
        setState((s) => ({ ...s, tripStatus: 'error', tripError }))
      }
    },
    [loadHeatmap],
  )

  const retryHeatmap = () => {
    if (state.request && state.trip && active.current)
      void loadHeatmap(state.request, state.trip, active.current.signal)
  }

  return { ...state, plan, retryHeatmap }
}
