import type { ReactNode } from 'react'

/** A table that scrolls inside its own box. The first cell of each row names the row. */
export function Table({ name, head, rows }: { name: string; head: string[]; rows: ReactNode[][] }) {
  return (
    // "relative" keeps the hidden text for screen readers inside the box, also while it scrolls.
    <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label={name}>
      <table className="w-full text-left">
        <thead>
          <tr className="border-b border-line text-quiet">
            {head.map((title, index) => (
              <th key={index} scope="col" className="py-3 pr-5 align-bottom font-normal last:pr-0">
                {title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index} className="border-b border-line">
              <th scope="row" className="min-w-28 py-3 pr-5 align-top font-normal">
                {row[0]}
              </th>
              {row.slice(1).map((cell, position) => (
                <td key={position} className="min-w-24 py-3 pr-5 align-top tabular-nums last:pr-0 sm:whitespace-nowrap">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
