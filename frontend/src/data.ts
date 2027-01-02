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

type ReviewRates = 'bugs_caught' | 'precision' | 'false_alarms'

export type ReviewVersion = {
  name: string
  reported_run: Record<ReviewRates, Rate>
  range: Record<ReviewRates, Range>
  all_runs: Record<ReviewRates, Rate>
}

export type FixVersion = {
  name: string
  reported_run: { bugs_fixed: Rate }
  range: { bugs_fixed: Range }
  runs: { bugs_fixed: Rate }[]
  all_runs: { bugs_fixed: Rate; trust: Rate }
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
  cases: { id: string }[]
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
