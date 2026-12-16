import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';
import { pct } from '../../utils/format';

const COLORS = {
  accuracy: '#3b82f6',
  precision: '#22c55e',
  recall: '#f59e0b',
  f1: '#06b6d4',
  macroF1: '#a855f7',
};

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded border border-surface-border bg-surface-raised px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-medium text-white">Round {label}</p>
      {payload.map((entry) => (
        <p key={entry.name} style={{ color: entry.color }}>
          {entry.name}: {pct(entry.value)}
        </p>
      ))}
    </div>
  );
}

const SERIES = [
  { key: 'accuracy', name: 'Accuracy' },
  { key: 'precision', name: 'Precision' },
  { key: 'recall', name: 'Recall' },
  { key: 'f1', name: 'Weighted F1' },
  { key: 'macroF1', name: 'Macro F1' },
];

export default function PerformanceLineChart({ data, domain = [0.6, 1] }) {
  // Only draw series that have at least one saved value.
  const series = SERIES.filter(({ key }) => data.some((d) => typeof d[key] === 'number'));
  return (
    <ResponsiveContainer width="100%" height={320}>
      <LineChart data={data} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#2a3544" />
        <XAxis
          dataKey="round"
          stroke="#6b7280"
          tick={{ fill: '#9ca3af', fontSize: 12 }}
          label={{ value: 'Communication Round', position: 'insideBottom', offset: -2, fill: '#6b7280', fontSize: 11 }}
        />
        <YAxis
          domain={domain}
          stroke="#6b7280"
          tick={{ fill: '#9ca3af', fontSize: 12 }}
          tickFormatter={(v) => `${(v * 100).toFixed(0)}%`}
        />
        <Tooltip content={<CustomTooltip />} />
        <Legend wrapperStyle={{ fontSize: 12, color: '#9ca3af' }} />
        {series.map(({ key, name }) => (
          <Line key={key} type="monotone" dataKey={key} name={name} stroke={COLORS[key]} strokeWidth={2} dot={{ r: 3 }} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
