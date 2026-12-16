import { getControlledSummary, getGlobalModelStats } from '../services/api';
import { useApi } from '../hooks/useApi';
import { StatCard, Card, LoadingSpinner, ErrorMessage, PageHeader, Badge } from '../components/ui';
import ConvergenceChart from '../components/charts/ConvergenceChart';
import ControlledSummaryTable, { EARLIER_LABEL, setupText } from '../components/ControlledSummary';
import { fixed, pct, text } from '../utils/format';

// Final-model comparison and per-round test loss from the Flower controlled runs.
function ControlledModelCard() {
  const { data: summary, loading, error, refetch } = useApi(getControlledSummary);
  if (loading) return <LoadingSpinner message="Loading controlled runs..." />;
  if (error) return <ErrorMessage message={error} onRetry={refetch} />;

  const qa = Object.fromEntries(summary.strategies.quality_aware.roundMeans.map((r) => [r.round, r.loss]));
  const allLosses = summary.strategies.fedavg.roundMeans.map((r) => ({ round: r.round, fedavg: r.loss, quality: qa[r.round] }));
  // Round 0 (untrained model) loss is far larger than later rounds; it is stated in text, not plotted.
  const initial = allLosses.find((r) => r.round === 0);
  const losses = allLosses.filter((r) => r.round >= 1);

  return (
    <div className="mb-10 space-y-6">
      <Card title="Global Model — Flower Controlled Runs" subtitle={setupText(summary)}>
        <ControlledSummaryTable summary={summary} />
      </Card>
      <Card
        title="Test Loss per Round"
        subtitle={`Mean across seeds on the fixed test subset, rounds 1–${losses.at(-1)?.round ?? ''}.`
          + (initial ? ` Round 0 (untrained initial model) mean loss: FedAvg ${fixed(initial.fedavg, 2)}, quality-aware ${fixed(initial.quality, 2)} — not plotted, as it would flatten the scale.` : '')
          + ' The centralised baseline has no rounds.'}
      >
        <ConvergenceChart
          data={losses}
          series={[
            { key: 'fedavg', name: 'FedAvg', color: '#f59e0b' },
            { key: 'quality', name: 'Quality-aware', color: '#3b82f6' },
          ]}
        />
      </Card>
    </div>
  );
}

export default function GlobalModel() {
  const { data: model, loading, error, refetch } = useApi(getGlobalModelStats);

  if (loading) return <LoadingSpinner message="Loading global model stats..." />;
  if (error) return <ErrorMessage message={error} onRetry={refetch} />;

  const lastLoss = model.convergence.at(-1)?.trainingLoss;

  return (
    <div>
      <PageHeader
        title="Global Model"
        subtitle="Aggregated federated model metrics from saved experiments"
        badge={model.mock ? 'Mock data (development)' : 'Flower controlled runs'}
      />

      <ControlledModelCard />

      <div className="mb-6 border-t border-surface-border pt-6">
        <h2 className="text-lg font-semibold text-white">{EARLIER_LABEL}</h2>
        <p className="mt-1 text-xs text-gray-500">
          Older artifacts/ results: a different, more class-balanced test set and smaller client data.
          Not comparable with the controlled runs above.
        </p>
      </div>

      <div className="mb-6 flex flex-wrap items-center gap-3">
        <Badge variant="ready">Offline results</Badge>
        <span className="text-sm text-gray-400">
          Architecture: <span className="font-mono text-white">{text(model.architecture)}</span>
        </span>
        <span className="text-sm text-gray-400">
          Model: <span className="text-white">{text(model.globalModel)}</span>
        </span>
      </div>

      <div className="mb-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Input Features" value={text(model.featureCount)} />
        <StatCard label="Classes" value={text(model.classCount)} />
        <StatCard label="Final Mean Local Loss" value={fixed(lastLoss)} variant="warning" trend={text(model.convergenceMethod)} />
        <StatCard label="ROC-AUC" value={fixed(model.rocAuc, 3)} variant="accent" />
      </div>

      <div className="mb-8 grid grid-cols-2 gap-4 lg:grid-cols-5">
        <StatCard label="Accuracy" value={pct(model.accuracy)} variant="success" />
        <StatCard label="Weighted Precision" value={pct(model.precision)} />
        <StatCard label="Weighted Recall" value={pct(model.recall)} />
        <StatCard label="Weighted F1" value={pct(model.f1)} variant="success" />
        <StatCard label="Macro F1" value={pct(model.macroF1)} variant="accent" />
      </div>

      <Card
        title="Loss Convergence"
        subtitle={`${text(model.convergenceMethod)} — mean local training loss per round (validation loss not saved)`}
        className="mb-8"
      >
        <ConvergenceChart data={model.convergence} />
      </Card>

      <Card title="Method Comparison" subtitle="Initial experiment and centralised baseline">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-surface-border text-left text-xs text-gray-500">
                <th className="pb-3 pr-4 font-medium">Method</th>
                <th className="pb-3 pr-4 font-medium">Accuracy</th>
                <th className="pb-3 pr-4 font-medium">Weighted F1</th>
                <th className="pb-3 pr-4 font-medium">Macro F1</th>
                <th className="pb-3 font-medium">Rounds</th>
              </tr>
            </thead>
            <tbody>
              {model.comparison.map((row) => (
                <tr key={row.method} className="border-b border-surface-border/50">
                  <td className="py-3 pr-4 font-medium text-white">{row.method}</td>
                  <td className="py-3 pr-4 font-mono text-gray-300">{pct(row.accuracy)}</td>
                  <td className="py-3 pr-4 font-mono text-gray-300">{pct(row.f1)}</td>
                  <td className="py-3 pr-4 font-mono text-gray-300">{pct(row.macroF1)}</td>
                  <td className="py-3 font-mono text-gray-300">{text(row.round)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
