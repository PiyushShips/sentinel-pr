import type { ReactNode } from 'react'
import type { Check, Failure, FailureList, Range, Site } from '../data'
import { CODE } from '../links'
import { Section, Words } from '../parts/basics'
import { Result } from '../parts/Result'
import { Table } from '../parts/Table'
import { dollars, spread, VERSION } from '../words'

const MEASURES: Record<string, string> = {
  bugs_caught: 'Bugs found',
  false_alarms: 'Clean pull requests with a false alarm',
  precision: 'Correct findings',
}

export function Evaluation({ site }: { site: Site }) {
  const { versions, targets, decisions, failures } = site
  const before = versions['003']
  const after = versions['004']
  const fixes = versions['005']
  const both = (name: string, value: (version: typeof before) => string) => [name, value(before), value(after)]
  const inRuns = (name: string, value: (run: (typeof fixes.runs)[number] | typeof fixes.all_runs) => string) => [
    name,
    ...fixes.runs.map(value),
    value(fixes.all_runs),
  ]
  const names = ['bugs_caught', 'precision', 'false_alarms'] as const
  return (
    <>
      <div className="mx-auto max-w-4xl px-5 pt-20 pb-16 text-center sm:pt-32 sm:pb-24">
        <h1 className="text-hero">
          <span className="block">Every result.</span> <span className="block">Every miss.</span>
        </h1>
        <p className="mx-auto mt-7 max-w-2xl text-lead text-quiet">
          {site.cases.length} pull requests that were never used to tune the agent, each reviewed {site.runs['004'].length}{' '}
          times by each version. Run 1 is the reported one, which was decided before the runs.
        </p>
      </div>

      <Section
        soft
        title="First the diff. Then the whole project."
        lead="Both versions have the same model and the same pull requests. The second one can also read files and search the code."
      >
        <h3 className="text-2xl">The reported run</h3>
        <div className="mt-4">
          <Table
            name="The reported run of both versions"
            head={['', 'Target', VERSION['003'], VERSION['004']]}
            rows={names.map((name) => [
              MEASURES[name],
              targets[name],
              before.reported_run[name].text,
              after.reported_run[name].text,
            ])}
          />
        </div>
        <h3 className="mt-16 text-2xl">All 3 runs</h3>
        <div className="mt-4">
          <Table
            name="All 3 runs of both versions"
            head={['', VERSION['003'], VERSION['004']]}
            rows={[
              ...names.map((name) => both(MEASURES[name]!, (version) => version.all_runs[name].text)),
              ...names.map((name) =>
                both(`${MEASURES[name]}, lowest and highest run`, (version) => between(version.range[name])),
              ),
              both('Found, easy bugs', (version) => version.all_runs.by_level.easy.text),
              both('Found, medium bugs', (version) => version.all_runs.by_level.medium.text),
              both('Found, hard bugs', (version) => version.all_runs.by_level.hard.text),
              both('Found, needs another file', (version) => version.all_runs.needs_another_file.yes.text),
              both('Found, needs no other file', (version) => version.all_runs.needs_another_file.no.text),
              both('Reviews that failed', (version) => version.all_runs.failed_reviews.text),
              both('Cost of a review', ({ per_review: each }) => dollars(each.average_cost_usd, each.cost_is_complete)),
              both('Cost of all runs', ({ per_review: each }) => dollars(each.total_cost_usd, each.cost_is_complete)),
              both('Seconds for a review', (version) => spread(version.per_review.seconds)),
              both('Steps in a review', (version) => spread(version.per_review.steps)),
              both('Tool calls in a review', (version) => spread(version.per_review.tool_calls)),
            ]}
          />
        </div>
        <Note>
          The grades are provisional: no independent person checked them. With {site.cases.length} small, synthetic pull
          requests, one bug more or less changes a result a lot. “Seconds”, “steps” and “tool calls” show the average, and
          the lowest and highest value.
        </Note>
        <Rule title="Do the tools stay?" answer={decisions['004'].keep_tools ? 'Yes' : 'No'} checks={decisions['004'].checks} />
      </Section>

      <Section
        title="A fix counts when a hidden test agrees."
        lead="The agent tried to fix every finding of the version with tools. It writes its own test. The hidden test decides, and the agent never sees it."
      >
        <Table
          name="The fixes in each run"
          head={['', 'Run 1, reported', 'Run 2', 'Run 3', 'All runs']}
          rows={[
            inRuns('Bugs with a verified fix', (run) => run.bugs_fixed.text),
            inRuns('Bugs fixed by the code that the reviewer suggested', (run) => run.bugs_fixed_by_suggested_code.text),
            inRuns('Tested fixes for planted bugs that are verified', (run) => run.trust.text),
            inRuns('Bugs fixed at the first try', (run) => run.fixed_at_the_first_try.text),
            ...(['tested', 'not fixed', 'declined', 'failed'] as const).map((result) => [
              `Findings: ${result}`,
              ...fixes.runs.map((run) => String(run.results[result])),
              '',
            ]),
            inRuns('Cost', (run) => dollars(run.known_cost_usd, run.cost_is_complete)),
          ]}
        />
        <Note>
          The target is {targets.bugs_fixed} bugs in the reported run. A bug that the review missed counts as not fixed. In{' '}
          {fixes.fixed_by_luck.text} of the verified fixes, the finding was about another problem, so that was partly luck. A
          fix cost {dollars(fixes.per_fix.average_cost_usd, fixes.per_fix.cost_is_complete)} on average, and took{' '}
          {spread(fixes.per_fix.seconds)} seconds with its tests. “Tested” isn’t “verified”: the agent declined{' '}
          {fixes.declined.text} findings, and {fixes.wrong_findings_tested.text} of the wrong ones still got a tested fix.
        </Note>
        <Rule
          title="Is it good enough to build on?"
          answer={decisions['005'].build_fix_command ? 'Yes' : 'Not by the rule'}
          checks={decisions['005'].checks}
        />
      </Section>

      <Section soft title="What went wrong." lead="Every failure in all final runs. Each one opens its details.">
        <div className="mx-auto max-w-3xl space-y-14">
          <Failures list="missed_bugs" failures={failures}>
            Bugs that the review missed
          </Failures>
          <Failures list="wrong_findings" failures={failures}>
            Findings graded wrong
          </Failures>
          <Failures list="false_alarms" failures={failures}>
            Clean pull requests with a false alarm
          </Failures>
          <Failures list="bugs_not_fixed" failures={failures}>
            Bugs without a verified fix
          </Failures>
          <Failures list="tested_not_verified" failures={failures}>
            Tested fixes that aren’t verified
          </Failures>
          <Failures list="wrong_findings_fixed" failures={failures}>
            Wrong findings that got a tested fix
          </Failures>
          <Failures list="failed_reviews" failures={failures}>
            Reviews that failed
          </Failures>
        </div>
      </Section>

      <Section title="Pull request by pull request." lead="What happened in each of the 3 runs, from top to bottom.">
        <Table
          name="Every pull request in every run"
          head={['Pull request', VERSION['003'], VERSION['004'], 'Fixes']}
          rows={site.cases.map((row) => [
            <>
              <span className="font-semibold">{row.title}</span>
              <span className="mt-1 block text-sm text-quiet">
                {row.id} · {row.kind === 'clean' ? 'clean' : `${row.level} bug`}
                {row.needs_file && ', needs another file'}
              </span>
            </>,
            ...(['003', '004'] as const).map((version) => (
              <ol>
                {row.reviews[version].map((review, index) => (
                  <li key={index}>
                    <ResultLink to={review.address} about={`${row.title}, ${VERSION[version]}, run ${index + 1}`}>
                      <Result outcome={review.outcome} />
                    </ResultLink>
                  </li>
                ))}
              </ol>
            )),
            <ol>
              {row.fixes.map((run, index) => (
                <li key={index}>
                  {run.length === 0 && <span className="inline-block py-0.5 text-quiet">no finding to fix</span>}
                  {run.map((fix, position) => (
                    <span key={fix.address}>
                      {position > 0 && <span className="text-quiet">, </span>}
                      <ResultLink to={fix.address} about={`${row.title}, fix, run ${index + 1}`}>
                        <Result outcome={fix.label} />
                      </ResultLink>
                    </span>
                  ))}
                </li>
              ))}
            </ol>,
          ])}
        />
        <Note>
          “Other real problem” means that the finding is true, but isn’t the planted bug. There is no hidden test for such a
          problem. Tuning runs aren’t shown here. They are saved with{' '}
          <a href={`${CODE}/tree/main/eval/results`} className="text-accent underline-offset-4 hover:underline">
            all other results
          </a>
          .
        </Note>
      </Section>
    </>
  )
}

function between({ lowest, highest }: Range): string {
  return lowest.text === highest.text ? lowest.text : `${lowest.text} to ${highest.text}`
}

function Note({ children }: { children: ReactNode }) {
  return <p className="mt-8 max-w-3xl text-sm leading-relaxed text-quiet">{children}</p>
}

function Rule({ title, answer, checks }: { title: string; answer: string; checks: Check[] }) {
  return (
    <div className="mt-20">
      <h3 className="text-2xl">
        {title} {answer}.
      </h3>
      <p className="mt-2 max-w-3xl text-quiet">
        The rule was fixed before the final runs. All of these had to be true, over all 3 runs.
      </p>
      <div className="mt-4">
        <Table
          name={title}
          head={['', 'Needed', 'Result', '']}
          rows={checks.map((check) => [
            MEASURES[check.measure] ?? check.measure.replace('the suggested code of 004', 'the suggested code'),
            check.needed,
            check.result.text,
            check.passed ? <span className="text-good">✓ passed</span> : <span className="text-bad">✕ not passed</span>,
          ])}
        />
      </div>
    </div>
  )
}

function Failures({
  list,
  failures,
  children,
}: {
  list: FailureList
  failures: Record<FailureList, Failure[]>
  children: string
}) {
  const rows = failures[list]
  return (
    <section aria-label={children}>
      <h3 className="flex items-baseline justify-between gap-6 border-b border-line pb-3 text-2xl">
        {children} <span className="text-quiet tabular-nums">{rows.length}</span>
      </h3>
      {rows.length === 0 ? (
        <p className="py-4 text-quiet">None in any run.</p>
      ) : (
        <ul>
          {inGroups(rows).map((group) => (
            <li
              key={group[0]!.address}
              className="flex flex-wrap items-baseline justify-between gap-x-8 gap-y-1 border-b border-line py-4"
            >
              <span className="min-w-60 flex-1">
                {group[0]!.title}
                {(group[0]!.finding ?? group[0]!.reason) && (
                  <span className="mt-1 block text-sm text-quiet">
                    <Words text={(group[0]!.finding ?? group[0]!.reason)!} />
                  </span>
                )}
              </span>
              <span className="flex flex-wrap gap-x-4 text-sm">
                <span className="text-quiet">{VERSION[group[0]!.version]}</span>
                {group.map((row) => (
                  <a
                    key={row.address}
                    href={`#/${row.address}`}
                    aria-label={`${row.title}, ${VERSION[row.version]}, run ${row.run}`}
                    className="text-accent underline-offset-4 hover:underline"
                  >
                    Run {row.run}
                  </a>
                ))}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

/** Put the runs of the same failure in one row. Other words of the agent stay in a row of their own. */
function inGroups(rows: Failure[]): Failure[][] {
  const groups = new Map<string, Failure[]>()
  for (const row of rows) {
    const key = [row.version, row.case, row.finding, row.reason].join(' ')
    groups.set(key, [...(groups.get(key) ?? []), row])
  }
  return [...groups.values()]
}

function ResultLink({ to, about, children }: { to: string; about: string; children: ReactNode }) {
  return (
    <a href={`#/${to}`} className="inline-block py-0.5 underline-offset-4 hover:underline">
      <span className="sr-only">{about}: </span>
      {children}
    </a>
  )
}
