import { screen, within } from '@testing-library/react'
import { expect, test } from 'vitest'
import type { FailureList } from '../src/data'
import { open, savedData } from './helpers'

const site = savedData()
const before = site.versions['003']
const after = site.versions['004']
const fixes = site.versions['005']

/** The cells of the only row that starts with this title, in one table. */
function cells(table: string, title: string) {
  const region = screen.getByRole('region', { name: table })
  const rows = within(region)
    .getAllByRole('row')
    .filter((row) => row.querySelector('th')!.textContent === title)
  expect(rows.length, title).toBe(1)
  return [...rows[0]!.querySelectorAll('td')].map((cell) => cell.textContent)
}

test('both versions are shown with the saved numbers', async () => {
  await open('#/evaluation')
  for (const [title, name] of [
    ['Bugs found', 'bugs_caught'],
    ['Correct findings', 'precision'],
    ['Clean pull requests with a false alarm', 'false_alarms'],
  ] as const) {
    expect(cells('The reported run of both versions', title)).toEqual([
      site.targets[name],
      before.reported_run[name].text,
      after.reported_run[name].text,
    ])
    const all = 'All 3 runs of both versions'
    expect(cells(all, title)).toEqual([before.all_runs[name].text, after.all_runs[name].text])
    const range = cells(all, `${title}, lowest and highest run`)
    for (const [index, version] of [before, after].entries()) {
      expect(range[index]).toContain(version.range[name].lowest.text)
      expect(range[index]).toContain(version.range[name].highest.text)
    }
  }
  expect(cells('All 3 runs of both versions', 'Cost of a review')).toEqual(['$0.0006', '$0.0014'])
  expect(cells('All 3 runs of both versions', 'Seconds for a review')).toEqual([
    '4.15 (1.65 to 12.28)',
    '6.02 (2.34 to 15.91)',
  ])
})

test('the fixes are shown with the saved numbers of every run', async () => {
  await open('#/evaluation')
  for (const [title, name] of [
    ['Bugs with a verified fix', 'bugs_fixed'],
    ['Bugs fixed by the code that the reviewer suggested', 'bugs_fixed_by_suggested_code'],
    ['Tested fixes for planted bugs that are verified', 'trust'],
    ['Bugs fixed at the first try', 'fixed_at_the_first_try'],
  ] as const) {
    expect(cells('The fixes in each run', title)).toEqual([...fixes.runs, fixes.all_runs].map((run) => run[name].text))
  }
  expect(cells('The fixes in each run', 'Findings: not fixed').slice(0, 3)).toEqual(['0', '1', '0'])
})

test.each([
  ['missed_bugs', 'Bugs that the review missed'],
  ['wrong_findings', 'Findings graded wrong'],
  ['false_alarms', 'Clean pull requests with a false alarm'],
  ['bugs_not_fixed', 'Bugs without a verified fix'],
  ['tested_not_verified', 'Tested fixes that aren’t verified'],
  ['wrong_findings_fixed', 'Wrong findings that got a tested fix'],
  ['failed_reviews', 'Reviews that failed'],
] as [FailureList, string][])('every failure in %s is there, with its details', async (list, title) => {
  await open('#/evaluation')
  const part = screen.getAllByRole('region', { name: title }).find((item) => item.tagName === 'SECTION')!
  const links = [...part.querySelectorAll('a')].map((link) => link.getAttribute('href')).sort()
  expect(links).toEqual(site.failures[list].map((row) => `#/${row.address}`).sort())
  expect(part.querySelector('h3')!.textContent).toContain(String(site.failures[list].length))
  expect(part.textContent!.includes('None in any run.')).toBe(links.length === 0)
})

test('every list of failures in the data is on the page', async () => {
  const text = await open('#/evaluation')
  expect(Object.keys(site.failures).length).toBe(7)
  expect(text.match(/None in any run\./g)!.length).toBe(
    Object.values(site.failures).filter((rows) => rows.length === 0).length,
  )
})

test('a failed review is listed with its reason, and is never a good result', async () => {
  const changed = savedData()
  const row = changed.cases.find((item) => item.kind === 'clean')!
  row.reviews['004'][0]!.outcome = 'failed'
  changed.failures.failed_reviews = [
    { version: '004', run: 1, case: row.id, title: row.title, address: row.reviews['004'][0]!.address, reason: 'Too slow' },
  ]
  const text = await open('#/evaluation', { 'site.json': changed })
  expect(text).toContain('Too slow')
  const link = screen.getByRole('link', { name: new RegExp(`^${row.title}, With tools, run 1:\\s*failed$`) })
  expect(link.querySelector('.text-bad')).not.toBeNull()
})

test('every pull request has a word for every run, and a link', async () => {
  await open('#/evaluation')
  const table = screen.getByRole('region', { name: 'Every pull request in every run' })
  const links = [...table.querySelectorAll('a')]
  const wanted = site.cases.flatMap((row) => [
    ...row.reviews['003'].map((item) => [item.address, item.outcome]),
    ...row.reviews['004'].map((item) => [item.address, item.outcome]),
    ...row.fixes.flat().map((item) => [item.address, item.label]),
  ])
  expect(wanted.length).toBe(170)
  expect(links.map((link) => link.getAttribute('href'))).toEqual(wanted.map(([address]) => `#/${address}`))
  links.forEach((link, index) => expect(link.textContent).toContain(wanted[index]![1]))
})

test('every percentage has its count, and the limits are there', async () => {
  const text = await open('#/evaluation')
  const percent = text.match(/\d+%/g)!.length
  // "at least 70%" is what the rule needs, and "70%" is a target. Neither is a result.
  const needed = [...site.decisions['004'].checks, ...site.decisions['005'].checks].filter((check) => check.needed.includes('%'))
  expect(text.match(/\d+ of \d+ \(\d+%\)/g)!.length).toBe(percent - needed.length - 1)
  for (const limit of [`${fixes.fixed_by_luck.text} of the verified fixes`, 'provisional', 'synthetic', '“Tested” isn’t “verified”', 'Tuning runs aren’t shown']) {
    expect(text).toContain(limit)
  }
})

test('the decisions are the saved ones', async () => {
  const text = await open('#/evaluation')
  expect(text).toContain('Do the tools stay? Yes.')
  expect(text).toContain('Is it good enough to build on? Yes.')
  const changed = savedData()
  changed.decisions['004'].keep_tools = false
  changed.decisions['004'].checks[0]!.passed = false
  const other = await open('#/evaluation', { 'site.json': changed })
  expect(other).toContain('Do the tools stay? No.')
  expect(other).toContain('✕ not passed')
})

test('the headlines of the website are true for the saved numbers', () => {
  const most = Math.max(...site.runs['003'].map((run) => run.bugs_caught.count))
  const least = Math.min(...site.runs['004'].map((run) => run.bugs_caught.count))
  expect(least, 'Reading more code found more bugs').toBeGreaterThan(most)
  expect(fixes.declined.count, 'It doesn’t question a finding').toBe(0)
})
