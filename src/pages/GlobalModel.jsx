import { getGlobalModelStats } from '../services/api';
import { useApi } from '../hooks/useApi';
import { StatCard, Card, LoadingSpinner, ErrorMessage, PageHeader, Badge } from '../components/ui';
import ConvergenceChart from '../components/charts/ConvergenceChart';
import { fixed, pct, text } from '../utils/format';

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
        badge={model.mock ? 'Mock data (development)' : 'Saved experiment artifacts'}
      />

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
