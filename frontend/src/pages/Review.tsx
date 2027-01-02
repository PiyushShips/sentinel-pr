import type { ReactNode } from 'react'
import { useData, type Review as ReviewData, type Site } from '../data'
import { DEMO } from '../links'
import { Section, TextLink, Words } from '../parts/basics'
import { Diff, type DiffNote } from '../parts/Diff'
import { Facts } from '../parts/Facts'
import { FindingCard, FindingText, lines } from '../parts/FindingCard'
import { Result } from '../parts/Result'
import { Trace } from '../parts/Trace'
import { VERSION } from '../words'
import { Message } from './Message'

export function Review({ id, site }: { id: string; site: Site }) {
  const loaded = useData<ReviewData>(`reviews/${id}.json`)
  if (loaded.state === 'loading') return <p className="sr-only">Loading</p>
  if (loaded.state === 'failed') {
    return <Message title="This review didn’t load.">It may not exist, or your connection was interrupted.</Message>
  }
  const review = loaded.data
  const onCase = review.version === 'github' ? null : review.pull_request
  const planted = onCase?.planted
  const notes: DiffNote[] = [
    ...(planted
      ? [{ file: planted.file, line: planted.lines[1], content: <PlantedMark at={planted.lines} /> }]
      : []),
    ...review.findings.map((finding) => ({
      file: finding.file,
      line: finding.last_line,
      content: <FindingCard finding={finding} />,
    })),
  ]
  // Sections take turns between white and gray, also when one of them is missing.
  const between = Number(Boolean(planted)) + Number(review.dropped.length > 0)
  const others = site.cases.find((row) => row.id === review.case)
  return (
    <>
      <div className="mx-auto max-w-5xl px-5 pt-16 pb-16 sm:pt-24">
        <p className="text-center text-sm">
          <TextLink to="#/reviews">All reviews</TextLink>
        </p>
        <h1 className="mx-auto mt-6 max-w-4xl text-center text-headline">
          {review.version === 'github' ? `Pull request #${review.pull_request.number}` : review.pull_request.title}
        </h1>
        <p className="mx-auto mt-5 max-w-2xl text-center text-lead text-quiet">
          {onCase ? (
            <Words text={onCase.description} />
          ) : (
            'A real review on GitHub. This pull request was also used for tuning, so it isn’t graded or part of any score.'
          )}
        </p>
        {review.version === 'github' && (
          <p className="mt-6 text-center text-lg">
            <TextLink to={`${DEMO}/pull/${review.pull_request.number}`}>See it on GitHub</TextLink>
          </p>
        )}
        <Facts
          made={review}
          first={[
            ['Result', <Result key="result" outcome={review.outcome} />],
            [
              'Version',
              review.version === 'github'
                ? VERSION.github
                : `${VERSION[review.version]}, run ${review.run}${review.reported ? ', reported' : ''}`,
            ],
            ...(onCase
              ? [
                  ['Pull request', onCase.id] as [string, ReactNode],
                  ['Known answer', onCase.kind === 'clean' ? 'clean' : `${onCase.level} bug`] as [string, ReactNode],
                ]
              : []),
          ]}
        />
      </div>

      {review.status !== 'finished' && (
        <Section title="This review failed.">
          <p className="text-center text-lead text-quiet">
            {review.error ?? 'The reason is not known'}. It says nothing about the pull request.
          </p>
        </Section>
      )}

      {onCase ? (
        <Section soft title="The change." lead={summary(review)}>
          <Diff blocks={onCase.diff} notes={notes} />
        </Section>
      ) : (
        <Section soft title="What it said." lead={summary(review)}>
          <div className="mx-auto max-w-3xl space-y-4">
            {review.findings.map((finding, index) => (
              <FindingCard key={index} finding={finding} />
            ))}
          </div>
        </Section>
      )}

      {planted && (
        <Section title="The planted bug." lead="The known answer. The agent never sees it.">
          <div className="mx-auto max-w-3xl">
            <p className="text-sm text-quiet">
              {planted.file}, {planted.lines[0] === planted.lines[1] ? 'line' : 'lines'} {[...new Set(planted.lines)].join(' to ')} ·{' '}
              {planted.type}
              {onCase.needs_file && ` · needs ${onCase.needs_file} to understand it`}
            </p>
            <p className="mt-2 text-lg leading-relaxed">
              <Words text={planted.explanation} />
            </p>
            <h3 className="mt-10 mb-4 text-2xl">The known fix</h3>
            <Diff blocks={planted.fix} />
          </div>
        </Section>
      )}

      {review.dropped.length > 0 && (
        <Section
          soft={Boolean(planted)}
          title="Dropped before anyone saw it."
          lead="Our own code checks each finding. These didn’t pass, so they weren’t shown or graded."
        >
          <div className="mx-auto max-w-3xl space-y-4">
            {review.dropped.map((item, index) => (
              <article key={index} className="rounded-xl border border-line p-5">
                <p className="mb-3 text-sm text-warn">– Dropped: {item.problem}</p>
                <FindingText finding={item.finding} />
              </article>
            ))}
          </div>
        </Section>
      )}

      <Section soft={between % 2 === 1} title="Step by step." lead="Each step is one call to the model. It can ask to read files, or give its findings.">
        <Trace made={review} answer={() => 'Gave its findings'} />
      </Section>

      {others && (
        <Section soft={between % 2 === 0} title="The same pull request, other runs.">
          <dl className="mx-auto grid max-w-3xl gap-10 sm:grid-cols-2">
            {(['003', '004'] as const).map((version) => (
              <div key={version}>
                <dt className="border-b border-line pb-3 text-xl font-semibold">{VERSION[version]}</dt>
                {others.reviews[version].map((item, index) => (
                  <dd key={index} className="border-b border-line">
                    <a
                      href={`#/${item.address}`}
                      aria-current={item.address === `reviews/${review.id}` ? 'page' : undefined}
                      className="flex justify-between gap-6 py-3 hover:underline underline-offset-4 aria-[current=page]:font-semibold"
                    >
                      <span>
                        Run {index + 1}
                        {item.address === `reviews/${review.id}` && ', this one'}
                      </span>
                      <Result outcome={item.outcome} />
                    </a>
                  </dd>
                ))}
              </div>
            ))}
          </dl>
        </Section>
      )}
    </>
  )
}

function summary(review: ReviewData): string {
  if (review.status !== 'finished') return 'The agent didn’t finish, so it gave no findings.'
  if (review.findings.length === 0) return 'The agent reported no problem.'
  const places = review.findings.map((finding) => `${finding.file}, ${lines(finding)}`).join(', and ')
  return review.findings.length === 1
    ? `The agent reported one problem, in ${places}.`
    : `The agent reported ${review.findings.length} problems, in ${places}.`
}

function PlantedMark({ at: [first, last] }: { at: [number, number] }) {
  return (
    <p className="text-sm font-semibold text-warn">
      <span aria-hidden="true">↑</span> The planted bug is here, at{' '}
      {first === last ? `line ${first}` : `lines ${first} to ${last}`}
    </p>
  )
}
