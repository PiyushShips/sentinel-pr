/** Code or output as it was saved. It scrolls inside its own box. */
export function Code({ name, text }: { name: string; text: string }) {
  return (
    <pre
      tabIndex={0}
      role="region"
      aria-label={name}
      className="relative max-h-128 overflow-auto rounded-xl border border-line bg-page p-4 font-mono text-[0.8125rem] leading-6"
    >
      <code>{text}</code>
    </pre>
  )
}
