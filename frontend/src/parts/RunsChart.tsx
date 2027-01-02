import { Bar, BarChart, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Rate } from '../data'

export type Group = { name: string; runs: Rate[] }

/** Three bars for each version, one for each run. Only the reported run has the accent color. */
export default function RunsChart({ groups }: { groups: Group[] }) {
  const rows = groups.map((group) => ({
    name: group.name,
    ...Object.fromEntries(group.runs.map((rate, index) => [`run${index + 1}`, rate.count])),
  }))
  const most = groups[0]?.runs[0]?.of ?? 0
  return (
    <ResponsiveContainer width="100%" height={320}>
      <BarChart data={rows} margin={{ top: 24, right: 0, bottom: 0, left: 0 }} barGap={2} barCategoryGap="12%">
        <XAxis
          dataKey="name"
          axisLine={{ stroke: 'var(--color-line)' }}
          tickLine={false}
          interval={0}
          tick={{ fill: 'var(--color-ink)', fontSize: 14 }}
          tickMargin={12}
          height={40}
        />
        <YAxis hide domain={[0, most]} />
        <Tooltip
          cursor={{ fill: 'var(--color-line)', fillOpacity: 0.35 }}
          formatter={(value, name) => [`${value} of ${most}`, name]}
          contentStyle={{
            background: 'var(--color-page)',
            border: '1px solid var(--color-line)',
            borderRadius: 12,
            fontSize: 14,
          }}
          itemStyle={{ color: 'var(--color-ink)' }}
          labelStyle={{ color: 'var(--color-quiet)' }}
        />
        {[1, 2, 3].map((run) => (
          <Bar
            key={run}
            dataKey={`run${run}`}
            name={run === 1 ? 'Run 1, reported' : `Run ${run}`}
            fill={run === 1 ? 'var(--color-accent)' : 'var(--color-mark)'}
            radius={[4, 4, 0, 0]}
            maxBarSize={24}
            isAnimationActive={false}
          >
            <LabelList position="top" fill="var(--color-ink)" fontSize={14} />
          </Bar>
        ))}
      </BarChart>
    </ResponsiveContainer>
  )
}
