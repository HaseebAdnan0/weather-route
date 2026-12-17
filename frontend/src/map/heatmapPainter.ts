/**
 * Draws the weather grid onto a canvas, one frame per slider position.
 *
 * Everything that depends only on the grid is worked out once: which four
 * cells surround each pixel, and how much each one counts. A frame is then
 * one pass over the pixels, so dragging the slider never waits on the
 * network or on geometry.
 */
import type { Condition, Grid, Heatmap, LngLat, Trip } from '../lib/api'
import { RISK_COLOR, RISKS, severity } from '../lib/risk'

export type HeatmapLayer = 'risk' | Condition

const PIXELS_PER_CELL = 12
const MAX_ALPHA = 190
const SHADES_PER_LEVEL = 64
const SHADES = buildShades()

export interface HeatmapPainter {
  canvas: HTMLCanvasElement
  corners: [LngLat, LngLat, LngLat, LngLat]
  /** Draw the weather at an hour. Decimals blend two hours. */
  paint: (hour: number, layer: HeatmapLayer) => void
}

export function createPainter(
  heatmap: Heatmap,
  limits: Trip['limits'],
): HeatmapPainter {
  const { grid } = heatmap
  const canvas = document.createElement('canvas')
  canvas.width = (grid.columns - 1) * PIXELS_PER_CELL
  canvas.height = (grid.rows - 1) * PIXELS_PER_CELL
  const context = canvas.getContext('2d')!
  const image = context.createImageData(canvas.width, canvas.height)
  const pixels = new Uint32Array(image.data.buffer)
  const blend = blendWeights(grid, canvas.width, canvas.height)
  const east = grid.west + (grid.columns - 1) * grid.step
  const north = grid.south + (grid.rows - 1) * grid.step

  return {
    canvas,
    corners: [
      [grid.west, north],
      [east, north],
      [east, grid.south],
      [grid.west, grid.south],
    ],
    paint(hour, layer) {
      const levels = cellLevels(heatmap, limits, hour, layer)
      for (let p = 0; p < pixels.length; p++) {
        if (!blend.coverage[p]) continue
        let level = 0
        for (let k = p * 4; k < p * 4 + 4; k++)
          level += levels[blend.cells[k]] * blend.weights[k]
        pixels[p] = shade(level, blend.coverage[p])
      }
      context.putImageData(image, 0, 0)
    },
  }
}

/** Risk level of every cell, as a decimal. */
export function cellLevels(
  heatmap: Heatmap,
  limits: Trip['limits'],
  hour: number,
  layer: HeatmapLayer,
): Float32Array {
  const conditions: Condition[] =
    layer === 'risk' ? ['wind', 'rain', 'snow'] : [layer]
  const levels = new Float32Array(heatmap.grid.cells.length)
  for (const condition of conditions) {
    const frames = heatmap[condition]
    const before = Math.min(Math.floor(hour), frames.length - 1)
    const after = Math.min(before + 1, frames.length - 1)
    const share = hour - before
    for (let i = 0; i < levels.length; i++) {
      const value =
        frames[before][i] + (frames[after][i] - frames[before][i]) * share
      levels[i] = Math.max(levels[i], severity(value, limits[condition]))
    }
  }
  return levels
}

/**
 * Four surrounding cells and their weights for every pixel.
 *
 * Coverage is the share of them that hold data. Cells without any borrow
 * from the nearest one that does, so colors fade out instead of jumping.
 */
export function blendWeights(grid: Grid, width: number, height: number) {
  const hasData = new Set(grid.cells)
  const nearest = Array.from({ length: grid.columns * grid.rows }, (_, cell) =>
    nearestCell(grid, cell),
  )
  const cells = new Int32Array(width * height * 4)
  const weights = new Float32Array(width * height * 4)
  const coverage = new Float32Array(width * height)
  // The map stretches the image evenly in Mercator, not in latitude.
  const top = mercator(grid.south + (grid.rows - 1) * grid.step)
  const bottom = mercator(grid.south)

  for (let y = 0; y < height; y++) {
    const lat = latitude(top + ((bottom - top) * (y + 0.5)) / height)
    const row = (lat - grid.south) / grid.step
    const r = Math.min(Math.max(Math.floor(row), 0), grid.rows - 2)
    for (let x = 0; x < width; x++) {
      const column = ((x + 0.5) / width) * (grid.columns - 1)
      const c = Math.min(Math.floor(column), grid.columns - 2)
      const k = (y * width + x) * 4
      for (let corner = 0; corner < 4; corner++) {
        const up = corner >> 1
        const right = corner & 1
        const cell = (r + up) * grid.columns + c + right
        const weight =
          (up ? row - r : 1 - (row - r)) *
          (right ? column - c : 1 - (column - c))
        cells[k + corner] = nearest[cell]
        weights[k + corner] = weight
        if (hasData.has(cell)) coverage[y * width + x] += weight
      }
    }
  }
  return { cells, weights, coverage }
}

/** Position in the weather lists of the closest cell with data. */
function nearestCell(grid: Grid, cell: number): number {
  const row = Math.floor(cell / grid.columns)
  const column = cell % grid.columns
  let best = 0
  let shortest = Infinity
  grid.cells.forEach((other, i) => {
    const gap = Math.hypot(
      Math.floor(other / grid.columns) - row,
      (other % grid.columns) - column,
    )
    if (gap < shortest) [best, shortest] = [i, gap]
  })
  return best
}

const mercator = (lat: number) =>
  Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360))

const latitude = (y: number) =>
  (Math.atan(Math.exp(y)) * 360) / Math.PI - 90

/** Pixel color as ABGR. Coverage fades the edge of the corridor. */
function shade(level: number, coverage: number): number {
  const index = Math.floor(level * SHADES_PER_LEVEL)
  const { color, alpha } = SHADES[Math.min(index, SHADES.length - 1)]
  return ((Math.round(alpha * coverage) << 24) | color) >>> 0
}

/**
 * One color per risk level, so a color change on the map is a rule limit.
 * Each level gets denser toward the next one, to show where it builds.
 */
function buildShades() {
  return RISKS.flatMap((risk, level) => {
    const rgb = parseInt(RISK_COLOR[risk].slice(1), 16)
    const color =
      ((rgb & 0xff) << 16) | (rgb & 0xff00) | ((rgb >> 16) & 0xff)
    return Array.from({ length: SHADES_PER_LEVEL }, (_, i) => {
      const within = i / SHADES_PER_LEVEL
      const strength = level ? 0.7 + 0.3 * within : 0.08 + 0.62 * within
      return { color, alpha: MAX_ALPHA * strength }
    })
  })
}
