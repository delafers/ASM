import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { FunnelMetrics, StageEfficiency } from '../types/api'

/** Цвет точки по % (аналог RdYlGn): низкий — красный, высокий — зелёный */
function effColor(pct: number): string {
  const t = Math.max(0, Math.min(1, pct / 100))
  const h = t * 120
  return `hsl(${h}, 72%, 42%)`
}

type Row = StageEfficiency & {
  shortLabel: string
  idx: number
}

function prepareRows(stages: StageEfficiency[]): Row[] {
  return stages.map((s, i) => ({
    ...s,
    idx: i + 1,
    shortLabel:
      s.stage_name.length > 22 ? `${s.stage_name.slice(0, 20)}…` : s.stage_name,
  }))
}

type Props = {
  data: FunnelMetrics
}

export function FunnelChart({ data }: Props) {
  const rows = prepareRows(data.stages)
  const p1 = data.P1
  const p2 = data.P2
  const bottleneckId = data.bottleneck_stage_id

  return (
    <div className="funnel-chart-wrap">
      <ResponsiveContainer width="100%" height={440}>
        <ComposedChart
          data={rows}
          margin={{ top: 16, right: 24, left: 8, bottom: 72 }}
        >
          <defs>
            <linearGradient id="areaFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#2563eb" stopOpacity={0.2} />
              <stop offset="100%" stopColor="#2563eb" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
          <XAxis
            dataKey="shortLabel"
            tick={{ fontSize: 11, fill: '#475569' }}
            interval={0}
            angle={-28}
            textAnchor="end"
            height={90}
          />
          <YAxis
            domain={[0, 108]}
            tickFormatter={(v) => `${v}%`}
            tick={{ fontSize: 12, fill: '#64748b' }}
            width={48}
            label={{
              value: '% на этапе',
              angle: -90,
              position: 'insideLeft',
              style: { fill: '#64748b', fontSize: 12 },
            }}
          />
          <Tooltip
            contentStyle={{
              borderRadius: 8,
              border: '1px solid #e2e8f0',
              boxShadow: '0 4px 12px rgb(15 23 42 / 0.08)',
            }}
            formatter={(value) => [`${Number(value).toFixed(2)}%`, 'Доля субъектов']}
            labelFormatter={(_, payload) => {
              const p = payload?.[0]?.payload as Row | undefined
              return p?.stage_name ?? ''
            }}
          />
          <ReferenceLine
            y={p1}
            stroke="#2563eb"
            strokeWidth={1.8}
            strokeDasharray="6 4"
            label={{
              value: `P1 = ${p1.toFixed(2)}%`,
              position: 'insideTopRight',
              fill: '#2563eb',
              fontSize: 11,
              fontWeight: 700,
            }}
          />
          <ReferenceLine
            y={p2}
            stroke="#16a34a"
            strokeWidth={1.8}
            strokeDasharray="2 5"
            label={{
              value: `P2 = ${p2.toFixed(2)}%`,
              position: 'insideBottomRight',
              fill: '#16a34a',
              fontSize: 11,
              fontWeight: 700,
            }}
          />
          <Area
            type="monotone"
            dataKey="efficiency_pct"
            stroke="none"
            fill="url(#areaFill)"
          />
          <Line
            type="monotone"
            dataKey="efficiency_pct"
            stroke="#334155"
            strokeWidth={2.2}
            dot={(props) => {
              const { cx, cy, payload } = props
              const row = payload as Row
              const isBn = row.stage_id === bottleneckId
              const fill = effColor(row.efficiency_pct)
              return (
                <g>
                  <circle
                    cx={cx}
                    cy={cy}
                    r={isBn ? 10 : 6}
                    fill={fill}
                    stroke={isBn ? '#dc2626' : '#334155'}
                    strokeWidth={isBn ? 2.5 : 1.2}
                  />
                </g>
              )
            }}
            activeDot={{ r: 8 }}
          />
        </ComposedChart>
      </ResponsiveContainer>
      <p className="funnel-chart-caption">
        Красная обводка — узкое место (
        {data.bottleneck_stage_name ?? '—'}
        ). Линии P1 (средняя заполненность) и P2 (прошли все этапы).
      </p>
    </div>
  )
}
