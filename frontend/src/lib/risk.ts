import type { Band, Risk } from './api'

export const RISKS: Risk[] = ['low', 'moderate', 'high', 'severe', 'no_travel']

export const RISK_LABEL: Record<Risk, string> = {
  low: 'Low',
  moderate: 'Moderate',
  high: 'High',
  severe: 'Severe',
  no_travel: 'No travel',
}

/** Keep in step with the --risk variables in index.css. */
export const RISK_COLOR: Record<Risk, string> = {
  low: '#2f8f83',
  moderate: '#f2b61b',
  high: '#ee7a1c',
  severe: '#cf2438',
  no_travel: '#5a1a6b',
}

/**
 * Where a value sits on the risk scale, as a decimal.
 *
 * 1.5 is halfway through moderate. The last band has no upper limit, so it
 * stays at its own level.
 */
export function severity(value: number, bands: Band[]): number {
  for (let i = bands.length - 1; i >= 0; i--) {
    const { start, risk } = bands[i]
    if (value < start) continue
    const level = RISKS.indexOf(risk)
    const next = bands[i + 1]
    return next ? level + (value - start) / (next.start - start) : level
  }
  return 0
}
