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
import { fixed } from '../../utils/format';

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded border border-surface-border bg-surface-raised px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-medium text-white">Round {label}</p>
      {payload.map((entry) => (
        <p key={entry.name} style={{ color: entry.color }}>
          {entry.name}: {fixed(entry.value)}
        </p>
      ))}
    </div>
  );
}

// `series` ([{ key, name, color }]) replaces the default training/validation lines.
export default function ConvergenceChart({ data, series }) {
  const hasValidation = data.some((d) => typeof d.validationLoss === 'number');
  return (
    <ResponsiveContainer width="100%" height={320}>
      <LineChart data={data} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#2a3544" />
        <XAxis dataKey="round" stroke="#6b7280" tick={{ fill: '#9ca3af', fontSize: 12 }} />
        <YAxis
          stroke="#6b7280"
          tick={{ fill: '#9ca3af', fontSize: 12 }}
          domain={['auto', 'auto']}
          tickFormatter={(v) => v.toFixed(4)}
          width={60}
        />
        <Tooltip content={<CustomTooltip />} />
        <Legend wrapperStyle={{ fontSize: 12, color: '#9ca3af' }} />
        {series ? series.map((s) => (
          <Line key={s.key} type="monotone" dataKey={s.key} name={s.name} stroke={s.color} strokeWidth={2} dot={{ r: 3 }} />
        )) : (
          <>
            <Line type="monotone" dataKey="trainingLoss" name="Training Loss" stroke="#3b82f6" strokeWidth={2} dot={{ r: 3 }} />
            {hasValidation && (
              <Line type="monotone" dataKey="validationLoss" name="Validation Loss" stroke="#ef4444" strokeWidth={2} dot={false} />
            )}
          </>
        )}
      </LineChart>
    </ResponsiveContainer>
  );
}
