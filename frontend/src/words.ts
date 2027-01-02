/** How saved values are written. An unknown value is never written as 0. */
import type { Spread } from './data'

export const VERSION = { '003': 'Diff only', '004': 'With tools', '005': 'Fix', github: 'On GitHub' } as const

export function dollars(value: number | null, complete = true): string {
  if (value === null) return 'not known'
  return `${complete ? '' : 'at least '}$${value.toFixed(4)}`
}

export function spread({ average, lowest, highest }: Spread): string {
  return `${average} (${lowest} to ${highest})`
}
