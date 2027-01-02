import type { ReactNode } from 'react'
import type { Made } from '../data'
import { CODE } from '../links'
import { dollars } from '../words'

/** Where a review or a fix comes from, and what it took. */
export function Facts({ made, first }: { made: Made; first: [string, ReactNode][] }) {
  const facts: [string, ReactNode][] = [
    ...first,
    ['Cost', dollars(made.cost_usd ?? made.known_cost_usd, made.cost_usd !== null)],
    ['Time', `${made.seconds} s`],
    ['Model', `${made.model}, prompt ${made.prompt_version}`],
    ['Date', made.date.slice(0, 10)],
    [
      'Agent',
      <a
        key="commit"
        href={`${CODE}/commit/${made.git_commit}`}
        className="font-mono text-[0.9em] text-accent underline-offset-4 hover:underline"
      >
        {made.git_commit.slice(0, 7)}
      </a>,
    ],
  ]
  return (
    <dl className="mx-auto mt-12 grid max-w-4xl grid-cols-2 gap-x-8 gap-y-6 border-t border-line pt-8 sm:grid-cols-4">
      {facts.map(([name, value]) => (
        <div key={name}>
          <dt className="text-sm text-quiet">{name}</dt>
          <dd className="mt-1">{value}</dd>
        </div>
      ))}
    </dl>
  )
}
