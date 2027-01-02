import type { DiffBlock } from '../data'

const ROW = { '+': 'bg-good-soft', '-': 'bg-bad-soft', ' ': '' }
const SIGN = { '+': 'text-good', '-': 'text-bad', ' ': '' }
const SPOKEN = { '+': 'added: ', '-': 'removed: ', ' ': '' }

/** Changed lines. Each has a sign, so the color is never the only difference. */
export function Diff({ blocks }: { blocks: DiffBlock[] }) {
  return blocks.map((block, index) => (
    <figure key={index} className="mt-4 overflow-hidden rounded-2xl border border-line bg-page first:mt-0">
      <figcaption className="border-b border-line px-4 py-2.5 font-mono text-xs break-all text-quiet">
        {block.file}
      </figcaption>
      <div
        className="relative overflow-x-auto py-2 font-mono text-[0.8125rem] leading-6"
        tabIndex={0}
        role="region"
        aria-label={`Changes in ${block.file}`}
      >
        <div className="w-max min-w-full">
          {block.lines.map((line, position) => (
            <div key={position} className={`flex pr-4 whitespace-pre ${ROW[line.kind]}`}>
              <span className="w-12 shrink-0 pr-3 text-right text-quiet select-none">{line.number}</span>
              <span className={`w-5 shrink-0 select-none ${SIGN[line.kind]}`} aria-hidden="true">
                {line.kind}
              </span>
              <span className="sr-only">{SPOKEN[line.kind]}</span>
              <code>{line.text || ' '}</code>
            </div>
          ))}
        </div>
      </div>
    </figure>
  ))
}
