import { getExperimentResults } from '../services/api';
import { useApi } from '../hooks/useApi';
import { Card, LoadingSpinner, ErrorMessage, PageHeader, DemoBadge } from '../components/ui';
import { ExperimentComparisonChart } from '../components/charts/ExperimentBarChart';

export default function Experiments() {
  const { data: results, loading, error, refetch } = useApi(getExperimentResults);

  if (loading) return <LoadingSpinner message="Loading experiment results..." />;
  if (error) return <ErrorMessage message={error} onRetry={refetch} />;

  const metrics = ['accuracy', 'precision', 'recall', 'f1', 'rocAuc', 'trainingTime', 'communicationRounds'];

  return (
    <div>
      <PageHeader
        title="Experiments"
        subtitle="Comparative evaluation of centralized, FedAvg, and proposed adaptive federated learning"
        badge="Prototype visualization"
      />

      <div className="mb-6 rounded-lg border border-accent-cyan/20 bg-accent-cyan/5 px-4 py-3">
        <div className="flex items-center gap-2">
          <DemoBadge label="Placeholder Values" />
          <span className="text-sm text-gray-400">
            Prototype visualization — values will be replaced by experimental results from the Python backend.
          </span>
        </div>
      </div>

      <Card title="Performance Comparison" subtitle="Grouped metrics across three learning approaches" className="mb-8">
        <ExperimentComparisonChart data={results} />
      </Card>

      <Card title="Detailed Results">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-surface-border text-left text-xs text-gray-500">
                <th className="pb-3 pr-4 font-medium">Method</th>
                {metrics.map((m) => (
                  <th key={m} className="pb-3 pr-4 font-medium capitalize">
                    {m === 'rocAuc' ? 'ROC-AUC' : m.replace(/([A-Z])/g, ' $1').trim()}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {results.map((row) => (
                <tr key={row.method} className="border-b border-surface-border/50">
                  <td className="py-3 pr-4 font-medium text-white">{row.method}</td>
                  {metrics.map((m) => (
                    <td key={m} className="py-3 pr-4 font-mono text-gray-300">
                      {['accuracy', 'precision', 'recall', 'f1', 'rocAuc'].includes(m)
                        ? `${(row[m] * 100).toFixed(1)}%`
                        : m === 'trainingTime'
                          ? `${row[m]} min`
                          : row[m]}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
