import { getExperimentResults, getFlowerRuns } from '../services/api';
import { useApi } from '../hooks/useApi';
import { Card, LoadingSpinner, ErrorMessage, PageHeader, DemoBadge } from '../components/ui';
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

const STRATEGY_LABELS = { fedavg: 'FedAvg', quality_aware: 'Quality-aware' };

// Loaded separately so a missing f1/runs folder never breaks the rest of the page.
function FlowerRunsCard() {
  const { data, loading, error } = useApi(getFlowerRuns);

  return (
    <Card
      title="Flower Simulation Runs"
      subtitle="FedAvg vs. quality-aware aggregation — final-round server evaluation from f1/runs"
      className="mt-8"
    >
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <DemoBadge label="Preliminary smoke tests" />
        <span className="text-xs text-gray-400">
          {data?.note ?? 'Smoke tests verify the pipeline; they are not research conclusions.'}
        </span>
      </div>

      {loading && <LoadingSpinner message="Loading Flower runs..." />}
      {error && <p className="text-sm text-accent-red">{error}</p>}
      {data && data.runs.length === 0 && <p className="text-sm text-gray-500">No completed Flower runs found.</p>}
      {data && data.runs.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-surface-border text-left text-xs text-gray-500">
                <th className="pb-3 pr-4 font-medium">Run</th>
                <th className="pb-3 pr-4 font-medium">Strategy</th>
                <th className="pb-3 pr-4 font-medium">Rounds</th>
                <th className="pb-3 pr-4 font-medium">Train rows / client</th>
                <th className="pb-3 pr-4 font-medium">Test rows</th>
                <th className="pb-3 pr-4 font-medium">Accuracy</th>
                <th className="pb-3 pr-4 font-medium">Macro F1</th>
                <th className="pb-3 pr-4 font-medium">Weighted F1</th>
              </tr>
            </thead>
            <tbody>
              {data.runs.map((run) => (
                <tr key={run.id} className="border-b border-surface-border/50">
                  <td className="py-3 pr-4 font-mono text-xs text-gray-400">
                    {run.id}
                    {run.preliminary && <span className="ml-2 text-accent-amber">(smoke test)</span>}
                  </td>
                  <td className="py-3 pr-4 font-medium text-white">{STRATEGY_LABELS[run.strategy] ?? text(run.strategy)}</td>
                  <td className="py-3 pr-4 font-mono text-gray-300">{text(run.config.rounds)}</td>
                  <td className="py-3 pr-4 font-mono text-gray-300">
                    {run.config['max-train-rows'] === 0 ? 'all' : text(run.config['max-train-rows'])}
                  </td>
                  <td className="py-3 pr-4 font-mono text-gray-300">{text(run.final.testRows)}</td>
                  <td className="py-3 pr-4 font-mono text-gray-300">{pct(run.final.accuracy)}</td>
                  <td className="py-3 pr-4 font-mono text-gray-300">{pct(run.final.macroF1)}</td>
                  <td className="py-3 pr-4 font-mono text-gray-300">{pct(run.final.weightedF1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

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

      <FlowerRunsCard />
    </div>
  );
}
