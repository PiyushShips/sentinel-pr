import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { cleanup, render, screen } from '@testing-library/react'
import { vi } from 'vitest'
import { App } from '../src/App'
import type { Site } from '../src/data'

const DATA = join(import.meta.dirname, '../public/data')

/** The data of the website, as `npm run data` made it. */
export function savedData<T = Site>(name = 'site.json'): T {
  return JSON.parse(readFileSync(join(DATA, name), 'utf8')) as T
}

/** Open an address, with the saved data or with other data in its place. */
export async function open(hash: string, changed: Record<string, unknown> = {}) {
  cleanup()
  vi.stubGlobal('scrollTo', () => {})
  vi.stubGlobal('ResizeObserver', class {
    observe() {}
    unobserve() {}
    disconnect() {}
  })
  vi.stubGlobal('fetch', async (address: string) => {
    const name = address.replace('./data/', '')
    try {
      return new Response(JSON.stringify(changed[name] ?? savedData(name)))
    } catch {
      return new Response('', { status: 404 })
    }
  })
  window.location.hash = hash
  render(<App />)
  await screen.findByRole('heading', { level: 1 })
  return document.querySelector('main')!.textContent!
}
