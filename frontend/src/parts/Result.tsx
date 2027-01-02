import type { Grade, Outcome } from '../data'

type Look = { sign: string; color: string }
const GOOD: Look = { sign: '✓', color: 'text-good' }
const BAD: Look = { sign: '✕', color: 'text-bad' }
const OPEN: Look = { sign: '–', color: 'text-warn' }

const LOOKS: Record<Outcome | Grade, Look> = {
  'planted bug': GOOD,
  wrong: BAD,
  caught: GOOD,
  'nothing found': GOOD,
  verified: GOOD,
  missed: BAD,
  'false alarm': BAD,
  failed: BAD,
  'not fixed': BAD,
  'tested, but not verified': BAD,
  'other real problem': OPEN,
  'not graded': OPEN,
  'tested, no hidden test': OPEN,
  declined: OPEN,
}

/** A result, always with its word. The sign and the color only help to find it. */
export function Result({ outcome }: { outcome: Outcome | Grade }) {
  const { sign, color } = LOOKS[outcome]
  return (
    <span className={color}>
      <span aria-hidden="true" className="mr-1.5 inline-block w-3 text-center">
        {sign}
      </span>
      {outcome}
    </span>
  )
}
