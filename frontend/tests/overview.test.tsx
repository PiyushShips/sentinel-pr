import { screen, within } from '@testing-library/react'
import { expect, test } from 'vitest'
import { open, savedData } from './helpers'

const site = savedData()

function number(title: string) {
  return screen.getByText(title, { selector: 'dt' }).parentElement!.textContent!
}

test('the three main numbers are the saved ones, each with its count, range and target', async () => {
  await open('#/')
  const reviews = site.versions['004']
  const fixes = site.versions['005']
  for (const [title, rate, range, target] of [
    ['Bugs found', reviews.reported_run.bugs_caught, reviews.range.bugs_caught, site.targets.bugs_caught],
    ['False alarms on clean code', reviews.reported_run.false_alarms, reviews.range.false_alarms, site.targets.false_alarms],
    ['Bugs with a verified fix', fixes.reported_run.bugs_fixed, fixes.range.bugs_fixed, site.targets.bugs_fixed],
  ] as const) {
    const text = number(title)
    expect(text).toContain(rate.text)
    expect(text).toContain(`${rate.count}of ${rate.of}`)
    expect(text).toContain(`${range.lowest.count} of ${range.lowest.of}`)
    expect(text).toContain(`${range.highest.count} of ${range.highest.of}`)
    expect(text).toContain(`Target: ${target}`)
  }
})

test('a changed number in the data changes the page', async () => {
  const changed = savedData()
  changed.versions['004'].reported_run.bugs_caught = { count: 3, of: 15, text: '3 of 15 (20%)' }
  await open('#/', { 'site.json': changed })
  expect(number('Bugs found')).toContain('3 of 15 (20%)')
  expect(number('Bugs found')).not.toContain('93%')
})

test('the chart has the same numbers in a table', async () => {
  await open('#/')
  const rows = within(screen.getByRole('table', { hidden: true })).getAllByRole('row', { hidden: true }).slice(1)
  const shown = rows.map((row) => [...row.querySelectorAll('td')].map((cell) => cell.textContent))
  expect(shown).toEqual([
    site.runs['003'].map((run) => run.bugs_caught.text),
    site.runs['004'].map((run) => run.bugs_caught.text),
    site.versions['005'].runs.map((run) => run.bugs_fixed.text),
  ])
})

test('every percentage has its count', async () => {
  const text = await open('#/')
  const all = text.match(/\d+%/g)!
  expect(all.length).toBeGreaterThan(8)
  expect(text.match(/\d+ of \d+ \(\d+%\)/g)!.length).toBe(all.length)
})

test('the limits are on the page', async () => {
  const text = await open('#/')
  for (const limit of [
    'synthetic',
    'no independent person checked the grades',
    '“Tested” isn’t “verified”',
    `did so for ${site.versions['005'].declined.text}`,
    `${site.versions['005'].wrong_findings_tested.text} still got a tested fix`,
    'Fixes don’t run on GitHub yet',
  ]) {
    expect(text).toContain(limit)
  }
})

test('the example is the saved one, and says how it was chosen', async () => {
  const text = await open('#/')
  expect(text).toContain(site.example.finding.title)
  expect(text).toContain(site.example.rule)
  for (const line of site.example.diff.flatMap((block) => block.lines)) {
    expect(text).toContain(line.text)
  }
  expect(screen.getByRole('link', { name: /whole review/ }).getAttribute('href')).toBe(`#/${site.example.review}`)
})

test('text from the model stays text', async () => {
  const changed = savedData()
  const attack = '<img src=x onerror=alert(1)> <script>alert(1)</script> `<b>` [x](javascript:alert(1))'
  changed.example.finding.title = attack
  changed.example.explanation = attack
  const text = await open('#/', { 'site.json': changed })
  expect(text).toContain('<img src=x onerror=alert(1)> <script>alert(1)</script>')
  expect(document.querySelector('main :is(img, script, b)')).toBeNull()
  expect(document.querySelector('[href^="javascript:"]')).toBeNull()
})
