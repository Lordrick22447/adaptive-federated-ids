import { getExperimentResults } from '../services/api';
import { useApi } from '../hooks/useApi';
import { Card, LoadingSpinner, ErrorMessage, PageHeader } from '../components/ui';
import { ExperimentComparisonChart } from '../components/charts/ExperimentBarChart';
import { pct, text } from '../utils/format';

const METRICS = [
  { key: 'accuracy', label: 'Accuracy', percent: true },
  { key: 'precision', label: 'Weighted Precision', percent: true },
  { key: 'recall', label: 'Weighted Recall', percent: true },
  { key: 'f1', label: 'Weighted F1', percent: true },
  { key: 'macroF1', label: 'Macro F1', percent: true },
  { key: 'communicationRounds', label: 'Rounds', percent: false },
];

const SUMMARY_METRICS = [
  { key: 'accuracy', label: 'Accuracy' },
  { key: 'macro_f1', label: 'Macro F1' },
  { key: 'weighted_f1', label: 'Weighted F1' },
];

const meanStd = (s) =>
  typeof s?.mean === 'number' && typeof s?.std === 'number'
    ? `${pct(s.mean, 2)} ± ${(s.std * 100).toFixed(2)}`
    : 'Unavailable';

export default function Experiments() {
  const { data, loading, error, refetch } = useApi(getExperimentResults);

  if (loading) return <LoadingSpinner message="Loading experiment results..." />;
  if (error) return <ErrorMessage message={error} onRetry={refetch} />;

  const results = data.results.map((r) => ({ ...r, label: `${r.method} (${r.setting})` }));
  const summary = data.nonIid?.repeatability?.summary ?? {};
  const seeds = new Set((data.nonIid?.repeatability?.runs ?? []).map((r) => r.Seed));

  return (
    <div>
      <PageHeader
        title="Experiments"
        subtitle="Centralised MLP, FedAvg, and quality-aware aggregation from saved experiment artifacts"
        badge={data.mock ? 'Mock data (development)' : 'Saved experiment artifacts'}
      />

      <Card title="Performance Comparison" subtitle="Grouped metrics by method and experimental setting" className="mb-8">
        <ExperimentComparisonChart data={results} />
      </Card>

      <Card title="Detailed Results" subtitle="Unavailable = not recorded in the saved artifacts" className="mb-8">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-surface-border text-left text-xs text-gray-500">
                <th className="pb-3 pr-4 font-medium">Method</th>
                <th className="pb-3 pr-4 font-medium">Setting</th>
                {METRICS.map((m) => (
                  <th key={m.key} className="pb-3 pr-4 font-medium">{m.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {results.map((row) => (
                <tr key={row.label} className="border-b border-surface-border/50">
                  <td className="py-3 pr-4 font-medium text-white">{row.method}</td>
                  <td className="py-3 pr-4 text-gray-400">{row.setting}</td>
                  {METRICS.map((m) => (
                    <td key={m.key} className="py-3 pr-4 font-mono text-gray-300">
                      {m.percent ? pct(row[m.key]) : text(row[m.key])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {Object.keys(summary).length > 0 && (
        <Card
          title="Non-IID Repeatability"
          subtitle={`Mean ± std (percentage points) across ${seeds.size} seeds`}
        >
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-surface-border text-left text-xs text-gray-500">
                  <th className="pb-3 pr-4 font-medium">Method</th>
                  {SUMMARY_METRICS.map((m) => (
                    <th key={m.key} className="pb-3 pr-4 font-medium">{m.label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.entries(summary).map(([method, stats]) => (
                  <tr key={method} className="border-b border-surface-border/50">
                    <td className="py-3 pr-4 font-medium text-white">{method}</td>
                    {SUMMARY_METRICS.map((m) => (
                      <td key={m.key} className="py-3 pr-4 font-mono text-gray-300">{meanStd(stats[m.key])}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
