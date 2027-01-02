import { fireEvent, screen } from '@testing-library/react'
import { expect, test } from 'vitest'
import type { Review } from '../src/data'
import { open, savedData } from './helpers'

const site = savedData()
const review = (id: string) => savedData<Review>(`reviews/${id}.json`)
const listed = () => [...document.querySelectorAll('main li a')].map((link) => link.getAttribute('href'))

test('all reviews are in the list, and the filters show the right ones', async () => {
  await open('#/reviews')
  expect(listed()).toEqual(site.reviews.map((item) => `#/reviews/${item.id}`))
  expect(screen.getByRole('status').textContent).toBe('128 of 128 reviews')
  fireEvent.change(screen.getByLabelText('Version'), { target: { value: '004' } })
  fireEvent.change(screen.getByLabelText('Result'), { target: { value: 'missed' } })
  expect(listed()).toEqual(['#/reviews/004-1-h8m1', '#/reviews/004-2-h8m1', '#/reviews/004-3-h8m1'])
  fireEvent.change(screen.getByLabelText('Version'), { target: { value: 'github' } })
  expect(listed()).toEqual([])
  expect(document.querySelector('main')!.textContent).toContain('No review has both.')
  fireEvent.change(screen.getByLabelText('Result'), { target: { value: 'all' } })
  expect(listed().length).toBe(8)
})

test('every review opens from its address, with its findings, steps and cost', async () => {
  for (const { id } of site.reviews) {
    const saved = review(id)
    const text = await open(`#/reviews/${id}`)
    for (const finding of [...saved.findings, ...saved.dropped.map((item) => item.finding)]) {
      expect(text, id).toContain(finding.title.replaceAll('`', ''))
    }
    expect(text.match(/Graded: /g)?.length ?? 0, id).toBe(saved.findings.filter((finding) => finding.grade).length)
    expect(text.match(/Step \d+/g)!.length, id).toBe(saved.steps.length)
    for (const step of saved.steps) expect(text, id).toContain(`$${step.cost_usd!.toFixed(6)}`)
    const calls = [...document.querySelectorAll('ol ul li')].map((item) => item.querySelector('code')!.textContent)
    expect(calls, id).toEqual(saved.steps.flatMap((step) => step.calls).map((call) => call.arguments.path ?? call.arguments.text))
    expect(text, id).toContain(`Together ${saved.seconds} seconds and $${saved.cost_usd!.toFixed(4)}`)
  }
}, 30_000)

test('each finding is directly below its last line, and the planted bug is marked', async () => {
  for (const id of ['004-1-a6j5', '004-3-g9t2', '003-1-l5y6']) {
    const saved = review(id)
    await open(`#/reviews/${id}`)
    const cards = [...document.querySelectorAll('figure article')]
    expect(cards.length).toBe(saved.findings.length)
    for (const card of cards) {
      const finding = saved.findings.find((item) => card.textContent!.includes(item.title.replaceAll('`', '')))!
      const line = card.parentElement!.parentElement!.firstElementChild!
      expect(line.firstElementChild!.textContent).toBe(String(finding.last_line))
      expect(card.closest('figure')!.querySelector('figcaption')!.textContent).toBe(finding.file)
    }
    const marks = document.querySelectorAll('figure p.text-warn')
    expect(marks.length).toBe(saved.kind === 'bug' ? 1 : 0)
  }
})

test('a dropped finding is shown, and is not counted as a finding', async () => {
  const text = await open('#/reviews/004-1-l5y6')
  expect(text).toContain('Dropped before anyone saw it.')
  expect(text).toContain('The agent reported no problem.')
})

test('a failed review does not look clean, and an unknown cost is not 0', async () => {
  const failed = {
    ...review('004-1-n3x8'),
    status: 'failed',
    outcome: 'failed',
    error: 'It took too long',
    cost_usd: null,
    known_cost_usd: 0.0003,
    steps: [{ problem: 'time', seconds: 120, tokens: null, calls: [], cost_usd: null }],
  }
  const text = await open('#/reviews/004-1-n3x8', { 'reviews/004-1-n3x8.json': failed })
  expect(text).toContain('This review failed.')
  expect(text).toContain('It took too long')
  expect(text).toContain('at least $0.0003')
  expect(text).toContain('cost not known')
  expect(text).not.toContain('reported no problem')
  const list = savedData()
  list.reviews[0]!.cost_usd = null
  expect(await open('#/reviews', { 'site.json': list })).toContain('not known')
})

test('reviews on GitHub are labeled, and link to their pull request', async () => {
  const text = await open('#/reviews/github-8')
  expect(text).toContain('used for tuning')
  expect(text).toContain('not graded')
  expect(screen.getByRole('link', { name: /See it on GitHub/ }).getAttribute('href')).toBe(
    'https://github.com/PiyushShips/sentinel-pr-demo/pull/4',
  )
})

test('text from a pull request or the model stays text', async () => {
  const attack = '<img src=x onerror=alert(1)><script>alert(1)</script> [x](javascript:alert(1))'
  const saved = review('004-1-a6j5') as Review & { version: '004' }
  const finding = { ...saved.findings[0]!, title: attack, reason: attack, suggested_code: attack, shown_by: attack, file: saved.findings[0]!.file }
  const pull = {
    ...saved.pull_request,
    title: attack,
    description: attack,
    diff: saved.pull_request.diff.map((block) => ({ ...block, lines: block.lines.map((line) => ({ ...line, text: attack })) })),
  }
  const call = { name: 'read_file', arguments: { path: attack }, lines: 1, characters: 1, shortened: false, problem: attack }
  const text = await open('#/reviews/004-1-a6j5', {
    'reviews/004-1-a6j5.json': {
      ...saved,
      findings: [finding],
      pull_request: pull,
      steps: [{ ...saved.steps[0]!, calls: [call] }],
      dropped: [{ problem: attack, finding }],
    },
  })
  expect(text.split(attack).length).toBeGreaterThan(8)
  expect(document.querySelector('main :is(img, script, iframe)')).toBeNull()
  expect(document.querySelector('[href^="javascript:"]')).toBeNull()
})

test('a review that does not exist says so', async () => {
  expect(await open('#/reviews/004-9-none')).toContain('This review didn’t load.')
})
