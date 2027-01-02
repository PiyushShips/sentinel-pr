import type { ReactNode } from 'react'
import type { Range, Rate } from '../data'

export function Section({
  title,
  lead,
  soft = false,
  children,
}: {
  title: string
  lead?: ReactNode
  soft?: boolean
  children: ReactNode
}) {
  return (
    <section className={soft ? 'bg-soft' : ''}>
      <div className="mx-auto max-w-5xl px-5 py-20 sm:py-32">
        <h2 className="mx-auto max-w-3xl text-center text-headline">{title}</h2>
        {lead && <p className="mx-auto mt-5 max-w-2xl text-center text-lead text-quiet">{lead}</p>}
        <div className="mt-12 sm:mt-16">{children}</div>
      </div>
    </section>
  )
}

export function TextLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <a href={to} className="text-accent hover:underline underline-offset-4">
      {children} <span aria-hidden="true">›</span>
    </a>
  )
}

/** A result as the main picture: the count, what it is out of, and all runs. */
export function BigNumber({
  rate,
  range,
  target,
  children,
}: {
  rate: Rate
  range: Range
  target: string
  children: ReactNode
}) {
  return (
    <div>
      <dt className="text-xl font-semibold">{children}</dt>
      <dd className="mt-3">
        <p>
          <span className="sr-only">{rate.text}</span>
          <span aria-hidden="true">
            <span className="text-number font-semibold">{rate.count}</span>
            <span className="ml-2 text-2xl text-quiet">of {rate.of}</span>
          </span>
        </p>
        <p className="mt-4 text-quiet">{inAllRuns(range)}</p>
        <p className="text-quiet">Target: {target}</p>
      </dd>
    </div>
  )
}

export function inAllRuns({ lowest, highest }: Range): string {
  return lowest.count === highest.count && lowest.of === highest.of
    ? `${lowest.count} of ${lowest.of} in each of 3 runs`
    : `${lowest.count} of ${lowest.of} to ${highest.count} of ${highest.of} in 3 runs`
}

/** Saved text, with `names` of code in another font. Everything stays plain text. */
export function Words({ text }: { text: string }) {
  return text.split(/(`[^`\n]+`)/).map((part, index) =>
    part.length > 2 && part.startsWith('`') && part.endsWith('`') ? (
      <code key={index} className="font-mono text-[0.9em] break-words">
        {part.slice(1, -1)}
      </code>
    ) : (
      part
    ),
  )
}
