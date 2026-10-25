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

const COLORS = {
  accuracy: '#3b82f6',
  precision: '#22c55e',
  recall: '#f59e0b',
  f1: '#06b6d4',
};

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded border border-surface-border bg-surface-raised px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-medium text-white">Round {label}</p>
      {payload.map((entry) => (
        <p key={entry.name} style={{ color: entry.color }}>
          {entry.name}: {(entry.value * 100).toFixed(1)}%
        </p>
      ))}
    </div>
  );
}

export default function PerformanceLineChart({ data }) {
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
          domain={[0.6, 1]}
          stroke="#6b7280"
          tick={{ fill: '#9ca3af', fontSize: 12 }}
          tickFormatter={(v) => `${(v * 100).toFixed(0)}%`}
        />
        <Tooltip content={<CustomTooltip />} />
        <Legend wrapperStyle={{ fontSize: 12, color: '#9ca3af' }} />
        <Line type="monotone" dataKey="accuracy" name="Accuracy" stroke={COLORS.accuracy} strokeWidth={2} dot={false} />
        <Line type="monotone" dataKey="precision" name="Precision" stroke={COLORS.precision} strokeWidth={2} dot={false} />
        <Line type="monotone" dataKey="recall" name="Recall" stroke={COLORS.recall} strokeWidth={2} dot={false} />
        <Line type="monotone" dataKey="f1" name="F1 Score" stroke={COLORS.f1} strokeWidth={2} dot={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}
