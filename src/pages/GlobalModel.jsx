import { getGlobalModelStats } from '../services/api';
import { useApi } from '../hooks/useApi';
import { StatCard, Card, LoadingSpinner, ErrorMessage, PageHeader, Badge, DemoBadge } from '../components/ui';
import ConvergenceChart from '../components/charts/ConvergenceChart';

export default function GlobalModel() {
  const { data: model, loading, error, refetch } = useApi(getGlobalModelStats);

  if (loading) return <LoadingSpinner message="Loading global model stats..." />;
  if (error) return <ErrorMessage message={error} onRetry={refetch} />;

  return (
    <div>
      <PageHeader
        title="Global Model"
        subtitle="Aggregated federated model status and convergence metrics"
        badge="Demo / Placeholder"
      />

      <div className="mb-6 flex flex-wrap items-center gap-3">
        <Badge variant={model.status === 'Training' ? 'training' : 'ready'}>
          {model.status}
        </Badge>
        <span className="text-sm text-gray-400">
          Architecture: <span className="font-mono text-white">{model.architecture}</span>
        </span>
        <DemoBadge label="Awaiting backend experiment" />
      </div>

      <div className="mb-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Current Round" value={model.currentRound} />
        <StatCard label="Training Loss" value={model.trainingLoss.toFixed(4)} variant="warning" />
        <StatCard label="Validation Loss" value={model.validationLoss.toFixed(4)} variant="warning" />
        <StatCard label="ROC-AUC" value={model.rocAuc.toFixed(3)} variant="accent" />
      </div>

      <div className="mb-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Accuracy" value={`${(model.accuracy * 100).toFixed(1)}%`} variant="success" />
        <StatCard label="Precision" value={`${(model.precision * 100).toFixed(1)}%`} />
        <StatCard label="Recall" value={`${(model.recall * 100).toFixed(1)}%`} />
        <StatCard label="F1 Score" value={`${(model.f1 * 100).toFixed(1)}%`} variant="success" />
      </div>

      <Card title="Loss Convergence" subtitle="Training and validation loss over communication rounds (prototype)" className="mb-8">
        <ConvergenceChart data={model.convergence} />
      </Card>

      <Card title="Method Comparison" subtitle="Placeholder values — will be replaced by experimental results">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-surface-border text-left text-xs text-gray-500">
                <th className="pb-3 pr-4 font-medium">Method</th>
                <th className="pb-3 pr-4 font-medium">Accuracy</th>
                <th className="pb-3 pr-4 font-medium">F1 Score</th>
                <th className="pb-3 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {model.comparison.map((row) => (
                <tr key={row.method} className="border-b border-surface-border/50">
                  <td className="py-3 pr-4 font-medium text-white">{row.method}</td>
                  <td className="py-3 pr-4 font-mono text-gray-300">{(row.accuracy * 100).toFixed(1)}%</td>
                  <td className="py-3 pr-4 font-mono text-gray-300">{(row.f1 * 100).toFixed(1)}%</td>
                  <td className="py-3">
                    <DemoBadge label="Placeholder" />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
