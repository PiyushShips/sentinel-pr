import type { Call, Made, Step } from '../data'
import { dollars } from '../words'

/** Every saved step in order: each call to the model, and what it asked to read. */
export function Trace({ made, answer }: { made: Made; answer: (step: Step) => string }) {
  return (
    <>
      <ol className="mx-auto max-w-3xl">
        {made.steps.map((step, index) => (
          <li key={index} className="grid gap-x-6 gap-y-2 border-t border-line py-5 sm:grid-cols-[4rem_1fr_auto]">
            <p className="text-quiet">Step {index + 1}</p>
            <div className="min-w-0">
              {step.problem ? (
                <p className="text-bad">✕ This call failed: {step.problem}</p>
              ) : step.calls.length > 0 ? (
                <ul className="space-y-2">
                  {step.calls.map((call, position) => (
                    <li key={position}>
                      <ToolCall call={call} />
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="font-semibold">{answer(step)}</p>
              )}
            </div>
            <p className="text-sm text-quiet tabular-nums sm:text-right">
              {step.seconds} s · {step.cost_usd === null ? 'cost not known' : `$${step.cost_usd.toFixed(6)}`}
              <span className="sm:block">
                <span className="sm:hidden"> · </span>
                {step.tokens ? `${number(step.tokens.input)} tokens in, ${number(step.tokens.output)} out` : 'tokens not known'}
              </span>
            </p>
          </li>
        ))}
      </ol>
      <p className="mx-auto max-w-3xl border-t border-line pt-5 text-sm leading-relaxed text-quiet">
        Together {made.seconds} seconds and {dollars(made.cost_usd ?? made.known_cost_usd, made.cost_usd !== null)}.{' '}
        {made.reading_limit && `It stopped reading at a limit: ${made.reading_limit}. `}
        What the model was thinking, and the text that it read, isn’t saved.
      </p>
    </>
  )
}

function ToolCall({ call }: { call: Call }) {
  const { path, text, first_line, last_line } = call.arguments
  const rest = Object.entries(call.arguments).filter(
    ([name]) => !['path', 'text', 'first_line', 'last_line'].includes(name),
  )
  return (
    <>
      <p className="break-words">
        {call.name === 'read_file' ? 'Read ' : call.name === 'search_code' ? 'Searched for ' : `${call.name} `}
        <code className="font-mono text-[0.9em]">{path ?? text}</code>
        {rest.map(([name, value]) => ` ${name}: ${value}`)}
      </p>
      <p className="text-sm text-quiet">
        {call.problem
          ? `Refused: ${call.problem}`
          : `${first_line !== undefined ? `Asked for lines ${first_line} to ${last_line}, and got` : 'Got'} ${number(call.lines)} lines`}
        {call.shortened && ', shortened at a limit'}
      </p>
    </>
  )
}

function number(value: number): string {
  return value.toLocaleString('en-US')
}
