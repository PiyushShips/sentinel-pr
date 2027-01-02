import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { expect, test } from 'vitest'
import { readRoute } from '../src/route'
import { open, savedData } from './helpers'

const SOURCE = join(import.meta.dirname, '../src')

test('each address opens its own page', () => {
  expect(readRoute('')).toEqual({ page: 'overview' })
  expect(readRoute('#/')).toEqual({ page: 'overview' })
  expect(readRoute('#/evaluation')).toEqual({ page: 'evaluation' })
  expect(readRoute('#/reviews')).toEqual({ page: 'reviews' })
  expect(readRoute('#/reviews/004-1-h8m1')).toEqual({ page: 'review', id: '004-1-h8m1' })
  expect(readRoute('#/fixes/1-a6j5-c44217126f')).toEqual({ page: 'fix', id: '1-a6j5-c44217126f' })
})

test.each(['#/nothing', '#/fixes', '#/reviews/', '#/reviews/a/b', '#/reviews/..%2Fsite', '#/evaluation/x', '#//x'])(
  '%s is not a page',
  (hash) => expect(readRoute(hash)).toEqual({ page: 'unknown' }),
)

test('an unknown address says so, and leads back', async () => {
  const text = await open('#/nothing')
  expect(text).toContain('This page doesn’t exist.')
  expect(document.querySelector('main a')!.getAttribute('href')).toBe('#/')
})

test('data that does not load is not shown as an empty result', async () => {
  const { cleanup, render, screen } = await import('@testing-library/react')
  const { vi } = await import('vitest')
  const { App } = await import('../src/App')
  cleanup()
  vi.stubGlobal('fetch', async () => new Response('', { status: 404 }))
  render(<App />)
  expect((await screen.findByRole('heading', { level: 1 })).textContent).toBe('The results didn’t load.')
})

test('the page names the commit it was made from', async () => {
  await open('#/')
  expect(document.querySelector('footer a')!.getAttribute('href')).toContain(savedData().commit)
})

const files = (readdirSync(SOURCE, { recursive: true }) as string[]).filter((name) => /\.(tsx?|css)$/.test(name))

test('colors are only in the one list', () => {
  expect(files.length).toBeGreaterThan(8)
  for (const name of files.filter((name) => name !== 'theme.css')) {
    const text = readFileSync(join(SOURCE, name), 'utf8')
    // A color such as #fff, rgb(…) or one of Tailwind's own, such as red-500.
    expect(text, name).not.toMatch(/['"\s[(]#[0-9a-f]{3,8}\b(?!\/)|\b(?:rgba?|hsla?|oklch)\(|-(?:red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|slate|gray|zinc|neutral|stone)-\d{2,3}\b/i)
  }
})

test('the code never puts text into the page as HTML', () => {
  for (const name of files) {
    expect(readFileSync(join(SOURCE, name), 'utf8'), name).not.toMatch(/dangerouslySetInnerHTML|innerHTML/)
  }
})

/** The contrast of two colors, as WCAG works it out. */
function contrast(one: string, two: string) {
  const light = (hex: string) => {
    const [r, g, b] = [1, 3, 5]
      .map((at) => parseInt(hex.slice(at, at + 2), 16) / 255)
      .map((part) => (part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4))
    return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!
  }
  const [low, high] = [light(one), light(two)].sort((a, b) => a - b)
  return (high! + 0.05) / (low! + 0.05)
}

test.each(['light', 'dark'])('text has enough contrast in %s mode', (mode) => {
  const [light, dark] = readFileSync(join(SOURCE, 'theme.css'), 'utf8').split('@media')
  const colors = Object.fromEntries(
    [...(mode === 'light' ? light! : dark!).matchAll(/--color-([\w-]+): (#[0-9a-f]{6})/g)].map((match) => [match[1], match[2]]),
  ) as Record<string, string>
  expect(Object.keys(colors).length).toBe(13)
  for (const text of ['ink', 'quiet', 'accent', 'good', 'bad', 'warn']) {
    for (const back of ['page', 'soft']) expect(contrast(colors[text]!, colors[back]!), `${text} on ${back}`).toBeGreaterThan(4.5)
  }
  for (const kind of ['good', 'bad']) {
    for (const text of [kind, 'ink', 'quiet']) {
      expect(contrast(colors[text]!, colors[`${kind}-soft`]!), `${text} on ${kind}-soft`).toBeGreaterThan(4.5)
    }
  }
  expect(contrast(colors['on-accent']!, colors.accent!)).toBeGreaterThan(4.5)
  expect(contrast(colors.mark!, colors.page!)).toBeGreaterThan(3)
})
