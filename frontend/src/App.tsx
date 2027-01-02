import { useEffect, useRef } from 'react'
import { useData, type Site } from './data'
import { CODE } from './links'
import { Evaluation } from './pages/Evaluation'
import { Message } from './pages/Message'
import { Overview } from './pages/Overview'
import { Review } from './pages/Review'
import { Reviews } from './pages/Reviews'
import { readRoute, useHash, type Route } from './route'

const TITLES: Record<Route['page'], string> = {
  overview: 'SentinelPR',
  evaluation: 'Evaluation · SentinelPR',
  reviews: 'Reviews · SentinelPR',
  review: 'Review · SentinelPR',
  fix: 'Fix · SentinelPR',
  unknown: 'Not found · SentinelPR',
}

export function App() {
  const hash = useHash()
  const route = readRoute(hash)
  const site = useData<Site>('site.json')
  const main = useRef<HTMLElement>(null)
  const first = useRef(true)

  useEffect(() => {
    document.title = TITLES[route.page]
    if (first.current) {
      first.current = false
      return
    }
    // A new page starts at its top, for the eye and for a screen reader.
    window.scrollTo(0, 0)
    main.current?.focus({ preventScroll: true })
  }, [hash, route.page])

  return (
    <>
      <button
        type="button"
        onClick={() => main.current?.focus()}
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-20 focus:bg-page focus:px-4 focus:py-2"
      >
        Skip to the content
      </button>
      <Bar page={route.page} />
      <main ref={main} tabIndex={-1}>
        {site.state === 'loading' && <p className="sr-only">Loading</p>}
        {site.state === 'failed' && (
          <Message title="The results didn’t load.">Check your connection, and reload the page.</Message>
        )}
        {site.state === 'ready' && <Page route={route} site={site.data} />}
      </main>
      {site.state === 'ready' && <Foot commit={site.data.commit} />}
    </>
  )
}

function Page({ route, site }: { route: Route; site: Site }) {
  if (route.page === 'overview') return <Overview site={site} />
  if (route.page === 'evaluation') return <Evaluation site={site} />
  if (route.page === 'reviews') return <Reviews reviews={site.reviews} />
  if (route.page === 'review') return <Review key={route.id} id={route.id} site={site} />
  if (route.page === 'unknown') {
    return <Message title="This page doesn’t exist.">The address may be old or incomplete.</Message>
  }
  return <Message title="Not built yet.">This page comes in a later step.</Message>
}

function Bar({ page }: { page: Route['page'] }) {
  const links = [
    { name: 'Evaluation', to: '#/evaluation', here: page === 'evaluation' },
    { name: 'Reviews', to: '#/reviews', here: page === 'reviews' || page === 'review' },
  ]
  return (
    <header className="sticky top-0 z-10 border-b border-line bg-page/85 backdrop-blur-lg">
      <nav aria-label="Main" className="mx-auto flex h-12 max-w-5xl items-center gap-5 px-5 text-sm sm:gap-8">
        <a href="#/" className="mr-auto py-3 font-semibold" aria-current={page === 'overview' ? 'page' : undefined}>
          SentinelPR
        </a>
        {links.map((link) => (
          <a
            key={link.name}
            href={link.to}
            aria-current={link.here ? 'page' : undefined}
            className="py-3 text-quiet hover:text-ink aria-[current=page]:text-ink"
          >
            {link.name}
          </a>
        ))}
        <a href={CODE} className="py-3 text-quiet hover:text-ink">
          Code
        </a>
      </nav>
    </header>
  )
}

function Foot({ commit }: { commit: string }) {
  return (
    <footer className="border-t border-line">
      <p className="mx-auto max-w-5xl px-5 py-8 text-sm text-quiet">
        Made only from saved results, at commit{' '}
        <a href={`${CODE}/commit/${commit}`} className="font-mono underline underline-offset-4 hover:text-ink">
          {commit.slice(0, 7)}
        </a>
        . No tracking, no cookies.
      </p>
    </footer>
  )
}
