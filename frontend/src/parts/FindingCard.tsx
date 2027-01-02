import type { Finding, GradedFinding } from '../data'
import { TextLink, Words } from './basics'
import { Code } from './Code'
import { Result } from './Result'

export function lines(finding: Finding): string {
  const { first_line: first, last_line: last } = finding
  return first === last ? `line ${first}` : `lines ${first} to ${last}`
}

export function FindingText({ finding }: { finding: Finding }) {
  return (
    <>
      <p className="text-sm text-quiet">
        {finding.file}, {lines(finding)} · severity {finding.severity}
      </p>
      <p className="mt-2 text-lg font-semibold">
        <Words text={finding.title} />
      </p>
      <p className="mt-1 leading-relaxed text-quiet">
        <Words text={finding.reason} />
      </p>
    </>
  )
}

/** A finding with its grade. One without a grade says so. */
export function FindingCard({ finding }: { finding: GradedFinding }) {
  return (
    <article className="max-w-3xl rounded-xl border border-line bg-page p-5">
      <p className="mb-3 flex flex-wrap justify-between gap-x-6 gap-y-1 text-sm">
        <span className="font-semibold">Finding</span>
        <span>
          {finding.grade && <span className="text-quiet">Graded: </span>}
          <Result outcome={finding.grade ?? 'not graded'} />
        </span>
      </p>
      <FindingText finding={finding} />
      {finding.suggested_code !== null && (
        <div className="mt-4">
          <p className="mb-2 text-sm text-quiet">Suggested code, which nobody ran before it was suggested</p>
          <Code name="Suggested code" text={finding.suggested_code} />
        </div>
      )}
      {finding.shown_by && (
        <p className="mt-4 text-sm leading-relaxed text-quiet">
          A small test looked at this claim: <Words text={finding.shown_by} />
        </p>
      )}
      {finding.fix && (
        <p className="mt-4">
          <TextLink to={`#/fixes/${finding.fix}`}>See how the agent fixed it</TextLink>
        </p>
      )}
    </article>
  )
}
