import type { ReactNode } from 'react'
import { TextLink } from '../parts/basics'

export function Message({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="mx-auto max-w-3xl px-5 py-32 text-center sm:py-48">
      <h1 className="text-headline">{title}</h1>
      <p className="mt-5 text-lead text-quiet">{children}</p>
      <p className="mt-8 text-lg">
        <TextLink to="#/">Back to the overview</TextLink>
      </p>
    </div>
  )
}
