import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';

const METHOD_COLORS = {
  'Centralized Learning': '#6b7280',
  'FedAvg': '#f59e0b',
  'Proposed Adaptive FL': '#3b82f6',
};

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded border border-surface-border bg-surface-raised px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-medium text-white">{label}</p>
      {payload.map((entry) => (
        <p key={entry.name} style={{ color: entry.color }}>
          {entry.name}: {typeof entry.value === 'number' && entry.value < 1 ? `${(entry.value * 100).toFixed(1)}%` : (entry.value ?? 'Unavailable')}
        </p>
      ))}
    </div>
  );
}

export default function ExperimentBarChart({ data, metric }) {
  const isPercent = ['accuracy', 'precision', 'recall', 'f1', 'rocAuc'].includes(metric);
  const chartData = [{ metric: metric.toUpperCase(), ...Object.fromEntries(data.map((d) => [d.method, d[metric]])) }];
  const methods = data.map((d) => d.method);

  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart data={chartData} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#2a3544" />
        <XAxis dataKey="metric" stroke="#6b7280" tick={{ fill: '#9ca3af', fontSize: 12 }} />
        <YAxis
          stroke="#6b7280"
          tick={{ fill: '#9ca3af', fontSize: 12 }}
          tickFormatter={isPercent ? (v) => `${(v * 100).toFixed(0)}%` : (v) => v}
          domain={isPercent ? [0.9, 1] : ['auto', 'auto']}
        />
        <Tooltip content={<CustomTooltip />} />
        <Legend wrapperStyle={{ fontSize: 11, color: '#9ca3af' }} />
        {methods.map((method) => (
          <Bar key={method} dataKey={method} fill={METHOD_COLORS[method] || '#3b82f6'} radius={[4, 4, 0, 0]} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

const SERIES_COLORS = ['#6b7280', '#f59e0b', '#3b82f6', '#f97316', '#22c55e', '#a855f7'];
const COMPARISON_METRICS = [
  { key: 'accuracy', label: 'ACCURACY' },
  { key: 'f1', label: 'WEIGHTED F1' },
  { key: 'macroF1', label: 'MACRO F1' },
];

// `data` rows need a unique `label`; missing metric values are left out of the bars.
export function ExperimentComparisonChart({ data }) {
  const chartData = COMPARISON_METRICS.map(({ key, label }) => ({
    metric: label,
    ...Object.fromEntries(data.map((d) => [d.label, typeof d[key] === 'number' ? d[key] : null])),
  }));
  const methods = data.map((d) => d.label);

  return (
    <ResponsiveContainer width="100%" height={360}>
      <BarChart data={chartData} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#2a3544" />
        <XAxis dataKey="metric" stroke="#6b7280" tick={{ fill: '#9ca3af', fontSize: 11 }} />
        <YAxis
          stroke="#6b7280"
          tick={{ fill: '#9ca3af', fontSize: 11 }}
          tickFormatter={(v) => `${(v * 100).toFixed(0)}%`}
          domain={[0.7, 1]}
          allowDataOverflow
        />
        <Tooltip content={<CustomTooltip />} />
        <Legend wrapperStyle={{ fontSize: 11, color: '#9ca3af' }} />
        {methods.map((method, i) => (
          <Bar key={method} dataKey={method} fill={SERIES_COLORS[i % SERIES_COLORS.length]} radius={[2, 2, 0, 0]} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}
