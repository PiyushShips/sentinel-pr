/** Addresses such as #/reviews/004-1-h8m1. The part after # never reaches the server. */
import { useSyncExternalStore } from 'react'

export type Route =
  | { page: 'overview' | 'evaluation' | 'reviews' | 'unknown' }
  | { page: 'review' | 'fix'; id: string }

export function readRoute(hash: string): Route {
  const [page, id, ...rest] = hash.replace(/^#?\/?/, '').split('/')
  if (rest.length > 0) return { page: 'unknown' }
  if (!page && !id) return { page: 'overview' }
  if (id === undefined && (page === 'evaluation' || page === 'reviews')) return { page }
  // The name becomes part of a file's address, so only the characters of an ID are allowed.
  if (id && /^[a-z0-9-]+$/.test(id)) {
    if (page === 'reviews') return { page: 'review', id }
    if (page === 'fixes') return { page: 'fix', id }
  }
  return { page: 'unknown' }
}

function listen(onChange: () => void) {
  window.addEventListener('hashchange', onChange)
  return () => window.removeEventListener('hashchange', onChange)
}

export function useHash(): string {
  return useSyncExternalStore(listen, () => window.location.hash)
}
