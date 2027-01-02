import type { ReactNode } from 'react'
import { lazy, Suspense } from 'react'
import type { Site } from '../data'
import { CODE, PULL_REQUESTS } from '../links'
import { BigNumber, Section, TextLink, Words } from '../parts/basics'
import { Diff } from '../parts/Diff'
import type { Group } from '../parts/RunsChart'

// The chart is the largest part of the website, so the text doesn't wait for it.
const RunsChart = lazy(() => import('../parts/RunsChart'))

export function Overview({ site }: { site: Site }) {
  const { versions, targets, runs, example } = site
  const reviews = versions['004']
  const fixes = versions['005']
  const bugs = reviews.reported_run.bugs_caught.of
  const groups: Group[] = [
    { name: 'Found, diff', runs: runs['003'].map((run) => run.bugs_caught) },
    { name: 'Found, tools', runs: runs['004'].map((run) => run.bugs_caught) },
    { name: 'Fixed', runs: fixes.runs.map((run) => run.bugs_fixed) },
  ]
  return (
    <>
      <div className="mx-auto max-w-4xl px-5 pt-24 pb-20 text-center sm:pt-40 sm:pb-32">
        <h1 className="text-hero">
          <span className="block">It finds the bug.</span> <span className="block">Then it tests the fix.</span>
        </h1>
        <p className="mx-auto mt-7 max-w-2xl text-lead text-quiet">
          SentinelPR is an AI agent that reviews pull requests, and tries out its own patches. A human decides on
          every merge.
        </p>
        <p className="mt-9">
          <a
            href="#/evaluation"
            className="inline-block rounded-full bg-accent px-6 py-3 text-lg text-on-accent hover:opacity-90"
          >
            See the results
          </a>
        </p>
      </div>

      <Section
        soft
        title="Measured on pull requests it was never tuned on."
        lead={`${site.cases.length} pull requests, ${bugs} of them with one planted bug. This is run 1 of ${fixes.runs.length}. It was chosen as the reported one before the runs started.`}
      >
        <dl className="grid gap-14 text-center sm:grid-cols-3 sm:gap-8">
          <BigNumber rate={reviews.reported_run.bugs_caught} range={reviews.range.bugs_caught} target={targets.bugs_caught}>
            Bugs found
          </BigNumber>
          <BigNumber
            rate={reviews.reported_run.false_alarms}
            range={reviews.range.false_alarms}
            target={targets.false_alarms}
          >
            False alarms on clean code
          </BigNumber>
          <BigNumber rate={fixes.reported_run.bugs_fixed} range={fixes.range.bugs_fixed} target={targets.bugs_fixed}>
            Bugs with a verified fix
          </BigNumber>
        </dl>
        <p className="mx-auto mt-14 max-w-2xl text-center text-quiet">
          The pull requests are small and synthetic, and the grades are provisional: no independent person checked
          them. A fix is verified when a hidden test passes, which the agent never sees.
        </p>
      </Section>

      <Section
        title="Reading more code found more bugs."
        lead="First the agent saw only the changed lines. Then it could open other files and search the code. Last, it had to fix what it found."
      >
        <figure className="mx-auto max-w-3xl">
          <figcaption className="text-sm text-quiet">
            <span className="block text-base font-semibold text-ink">Bugs in each run, of {bugs}</span>
            <span className="mt-2 flex gap-5">
              <Key className="bg-accent">Run 1, reported</Key>
              <Key className="bg-mark">Runs 2 and 3</Key>
            </span>
          </figcaption>
          <div className="mt-4 h-80" aria-hidden="true">
            <Suspense>
              <RunsChart groups={groups} />
            </Suspense>
          </div>
          <details className="mt-6 text-sm">
            <summary className="cursor-pointer py-2 text-accent">Show the numbers as a table</summary>
            <RunsTable groups={groups} />
          </details>
        </figure>
      </Section>

      <Section soft title="One bug, from finding to fix." lead={`From the pull request “${example.title}”.`}>
        <div className="mx-auto max-w-3xl">
          <h3 className="text-2xl">What it found</h3>
          <p className="mt-3 text-lg font-semibold">
            <Words text={example.finding.title} />
          </p>
          <p className="mt-2 leading-relaxed text-quiet">
            <Words text={example.finding.reason} />
          </p>
          <h3 className="mt-14 text-2xl">How it fixed it</h3>
          <p className="mt-3 mb-6 leading-relaxed text-quiet">
            <Words text={example.explanation} />
          </p>
          <Diff blocks={example.diff} />
          <p className="mt-8 flex flex-wrap gap-x-8 gap-y-3 text-lg">
            <TextLink to={`#/${example.review}`}>See the whole review</TextLink>
            <TextLink to={`#/${example.fix}`}>See the fix and its test</TextLink>
          </p>
          <p className="mt-8 text-sm text-quiet">Not picked by hand. {example.rule}</p>
        </div>
      </Section>

      <Section title="What these numbers can’t show." lead="Good results on a small test are still results on a small test.">
        <dl className="mx-auto grid max-w-4xl gap-x-14 gap-y-10 sm:grid-cols-2">
          <Limit title="The test is small.">
            The pull requests are synthetic, and all belong to one small app. Real projects are larger and messier.
          </Limit>
          <Limit title="The grades are provisional.">
            Each finding was compared with a known answer, but no independent person checked the grades.
          </Limit>
          <Limit title="“Tested” isn’t “verified”.">
            A tested fix passes the agent’s own test. Only a verified one passes the hidden test too.
          </Limit>
          <Limit title="It doesn’t question a finding.">
            The agent may decline a finding, and did so for {fixes.declined.text}. Of the findings graded wrong,{' '}
            {fixes.wrong_findings_tested.text} still got a tested fix. A human has to decide.
          </Limit>
          <Limit title="Fixes don’t run on GitHub yet.">
            Reviews work on real pull requests. Fixes were only tried on the test cases.
          </Limit>
          <Limit title="Failures are part of it.">
            Every missed bug, false alarm and failed fix is listed. <TextLink to="#/evaluation">See all of them</TextLink>
          </Limit>
        </dl>
      </Section>

      <Section soft title="Look for yourself.">
        <p className="flex flex-wrap justify-center gap-x-10 gap-y-4 text-lead">
          <TextLink to={CODE}>Read the code</TextLink>
          <TextLink to={PULL_REQUESTS}>See its reviews on GitHub</TextLink>
        </p>
      </Section>
    </>
  )
}

function Key({ className, children }: { className: string; children: string }) {
  return (
    <span className="flex items-center gap-2">
      <span className={`size-2.5 rounded-xs ${className}`} />
      {children}
    </span>
  )
}

function Limit({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="border-t border-line pt-5">
      <dt className="text-xl font-semibold">{title}</dt>
      <dd className="mt-2 leading-relaxed text-quiet">{children}</dd>
    </div>
  )
}

function RunsTable({ groups }: { groups: Group[] }) {
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Bugs in each run">
      <table className="w-full text-left">
        <thead>
          <tr className="border-b border-line text-quiet">
            <th className="py-2 pr-4 font-normal">Version</th>
            {[1, 2, 3].map((run) => (
              <th key={run} className="py-2 pr-4 font-normal">
                Run {run}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {groups.map((group) => (
            <tr key={group.name} className="border-b border-line">
              <th className="py-2 pr-4 font-normal">{group.name}</th>
              {group.runs.map((rate, index) => (
                <td key={index} className="py-2 pr-4 whitespace-nowrap tabular-nums">
                  {rate.text}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
