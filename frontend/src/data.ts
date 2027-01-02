/** The data that scripts/dashboard/build.py makes. Nothing is calculated here. */
import { useEffect, useState } from 'react'

export type Rate = { count: number; of: number; text: string }
export type Range = { lowest: Rate; highest: Rate }

export type DiffLine = { kind: '+' | '-' | ' '; number: number | null; text: string }
export type DiffBlock = { file: string; lines: DiffLine[] }

export type Finding = {
  file: string
  first_line: number
  last_line: number
  severity: string
  title: string
  reason: string
  suggested_code: string | null
}

export type Spread = { average: number; lowest: number; highest: number }
type Cost = { known_cost_usd: number; cost_is_complete: boolean }
type FixRates = Record<'bugs_fixed' | 'bugs_fixed_by_suggested_code' | 'trust' | 'fixed_at_the_first_try', Rate>

/** What happened, in the words of build.py. */
export type Outcome =
  | 'caught'
  | 'missed'
  | 'nothing found'
  | 'false alarm'
  | 'other real problem'
  | 'failed'
  | 'not graded'
  | 'verified'
  | 'tested, but not verified'
  | 'tested, no hidden test'
  | 'not fixed'
  | 'declined'

export type Grade = 'planted bug' | 'other real problem' | 'wrong'

export type GradedFinding = Finding & { grade: Grade | null; shown_by: string | null; fix: string | null }

export type Call = {
  name: string
  arguments: Record<string, string | number>
  lines: number
  characters: number
  shortened: boolean
  problem: string | null
}

export type Step = {
  problem: string | null
  seconds: number
  tokens: { input: number; output: number } | null
  calls: Call[]
  cost_usd: number | null
  attempt?: number
}

export type Version = '003' | '004' | 'github'

export type PullRequest = {
  id: string
  title: string
  description: string
  kind: 'bug' | 'clean'
  level: string | null
  needs_file: string | null
  planted: { type: string; file: string; lines: [number, number]; function: string; explanation: string; fix: DiffBlock[] } | null
  diff: DiffBlock[]
}

/** What every review and every fix has. */
export type Made = {
  id: string
  run: number
  reported: boolean
  file: string
  date: string
  git_commit: string
  prompt_version: number
  model: string
  status: string | null
  error: string | null
  reading_limit: string | null
  cost_usd: number | null
  known_cost_usd: number
  seconds: number
  steps: Step[]
}

type OnCase = { version: '003' | '004'; case: string; kind: 'bug' | 'clean'; pull_request: PullRequest }
type OnGitHub = {
  version: 'github'
  case: null
  kind: null
  pull_request: { repository: string; number: number; commit: string }
}

export type Review = Made & {
  outcome: Outcome
  findings: GradedFinding[]
  dropped: { problem: string; finding: Finding }[]
} & (OnCase | OnGitHub)

export type ListedReview = {
  id: string
  version: Version
  run: number
  reported: boolean
  case: string | null
  kind: 'bug' | 'clean' | null
  outcome: Outcome
  cost_usd: number | null
  seconds: number
  title: string | null
  number: number | null
  findings: number
}

export type Check = { measure: string; needed: string; result: Rate; passed: boolean }

export type CaseRow = {
  id: string
  title: string
  kind: 'bug' | 'clean'
  level: string | null
  needs_file: boolean
  reviews: Record<'003' | '004', { outcome: Outcome; address: string }[]>
  fixes: { label: Outcome; address: string }[][]
}

export type Failure = {
  version: '003' | '004' | '005'
  run: number
  case: string
  title: string
  address: string
  finding?: string
  reason?: string
}

export type FailureList =
  | 'failed_reviews'
  | 'missed_bugs'
  | 'wrong_findings'
  | 'false_alarms'
  | 'bugs_not_fixed'
  | 'tested_not_verified'
  | 'wrong_findings_fixed'

type ReviewRates = 'bugs_caught' | 'precision' | 'false_alarms'

export type ReviewVersion = {
  name: string
  reported_run: Record<ReviewRates, Rate>
  range: Record<ReviewRates, Range>
  all_runs: Record<ReviewRates, Rate> & {
    failed_reviews: Rate
    by_level: Record<'easy' | 'medium' | 'hard', Rate>
    needs_another_file: Record<'yes' | 'no', Rate>
  }
  per_review: {
    cost_is_complete: boolean
    average_cost_usd: number
    total_cost_usd: number
    seconds: Spread
    steps: Spread
    tool_calls: Spread
  }
}

export type FixVersion = {
  name: string
  reported_run: { bugs_fixed: Rate }
  range: { bugs_fixed: Range }
  runs: (FixRates & Cost & { results: Record<'tested' | 'not fixed' | 'declined' | 'failed', number> })[]
  all_runs: FixRates & Cost & { fixes: number }
  per_fix: { cost_is_complete: boolean; average_cost_usd: number; seconds: Spread }
  fixed_by_luck: Rate
  declined: Rate
  wrong_findings_tested: Rate
}

export type Example = {
  rule: string
  case: string
  title: string
  finding: Finding
  explanation: string
  diff: DiffBlock[]
  review: string
  fix: string
}

export type Site = {
  commit: string
  targets: Record<ReviewRates | 'bugs_fixed', string>
  versions: { '003': ReviewVersion; '004': ReviewVersion; '005': FixVersion }
  runs: Record<'003' | '004', { bugs_caught: Rate }[]>
  decisions: {
    '004': { keep_tools: boolean; checks: Check[] }
    '005': { build_fix_command: boolean; checks: Check[] }
  }
  cases: CaseRow[]
  failures: Record<FailureList, Failure[]>
  reviews: ListedReview[]
  example: Example
}

export type Loaded<T> = { state: 'loading' } | { state: 'failed' } | { state: 'ready'; data: T }

/** Load one file of the data. */
export function useData<T>(name: string): Loaded<T> {
  const [loaded, setLoaded] = useState<Loaded<T>>({ state: 'loading' })
  useEffect(() => {
    let current = true
    setLoaded({ state: 'loading' })
    fetch(`./data/${name}`)
      .then((response) => {
        if (!response.ok) throw new Error(String(response.status))
        return response.json() as Promise<T>
      })
      .then((data) => current && setLoaded({ state: 'ready', data }))
      .catch(() => current && setLoaded({ state: 'failed' }))
    return () => {
      current = false
    }
  }, [name])
  return loaded
}
