import { useState } from 'react'
import type { ListedReview, Outcome, Version } from '../data'
import { Result } from '../parts/Result'
import { dollars, VERSION } from '../words'

const ALL = 'all'

export function Reviews({ reviews }: { reviews: ListedReview[] }) {
  const [version, setVersion] = useState<Version | typeof ALL>(ALL)
  const [outcome, setOutcome] = useState<Outcome | typeof ALL>(ALL)
  const shown = reviews.filter(
    (review) => (version === ALL || review.version === version) && (outcome === ALL || review.outcome === outcome),
  )
  const versions = [...new Set(reviews.map((review) => review.version))]
  const outcomes = [...new Set(reviews.map((review) => review.outcome))]
  return (
    <div className="mx-auto max-w-5xl px-5 pt-20 pb-24 sm:pt-32">
      <h1 className="text-center text-hero">Every review.</h1>
      <p className="mx-auto mt-7 max-w-2xl text-center text-lead text-quiet">
        Open one to see the change, what the agent said about it, and each step that it took.
      </p>
      <div className="mt-14 flex flex-wrap items-end gap-x-6 gap-y-4">
        <Choice name="Version" value={version} onChange={(value) => setVersion(value as Version)}>
          {versions.map((name) => [name, VERSION[name]])}
        </Choice>
        <Choice name="Result" value={outcome} onChange={(value) => setOutcome(value as Outcome)}>
          {outcomes.map((name) => [name, name])}
        </Choice>
        <p role="status" className="ml-auto py-2 text-sm text-quiet">
          {shown.length} of {reviews.length} reviews
        </p>
      </div>
      {shown.length === 0 && <p className="border-t border-line py-10 text-quiet">No review has both.</p>}
      <ul className="mt-5 border-b border-line">
        {shown.map((review) => (
          <li key={review.id} className="border-t border-line">
            <a
              href={`#/reviews/${review.id}`}
              className="grid gap-x-6 gap-y-1 py-4 hover:bg-soft sm:grid-cols-[1fr_11rem_12rem_9rem] sm:items-baseline"
            >
              <span className="font-semibold">
                {review.title ?? `Pull request #${review.number}`}
                {review.case && <span className="ml-2 text-sm font-normal text-quiet">{review.case}</span>}
              </span>
              <span className="text-sm text-quiet">
                {VERSION[review.version]}
                {review.version !== 'github' && `, run ${review.run}`}
              </span>
              <span className="text-sm">
                <Result outcome={review.outcome} />
              </span>
              <span className="text-sm text-quiet tabular-nums sm:text-right">
                {dollars(review.cost_usd)} · {review.seconds} s
              </span>
            </a>
          </li>
        ))}
      </ul>
      <p className="mt-8 max-w-3xl text-sm leading-relaxed text-quiet">
        The reviews on GitHub are of pull requests that were also used for tuning. They show that it works there, and they
        aren’t graded or part of any score.
      </p>
    </div>
  )
}

function Choice({
  name,
  value,
  onChange,
  children,
}: {
  name: string
  value: string
  onChange: (value: string) => void
  children: string[][]
}) {
  return (
    <label className="text-sm text-quiet">
      {name}
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="mt-1 block rounded-lg border border-line bg-page px-3 py-2 text-base text-ink"
      >
        <option value={ALL}>All</option>
        {children.map(([key, text]) => (
          <option key={key} value={key}>
            {text}
          </option>
        ))}
      </select>
    </label>
  )
}
