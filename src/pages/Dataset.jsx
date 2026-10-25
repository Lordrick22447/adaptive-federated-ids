import { getDatasetStats } from '../services/api';
import { useApi } from '../hooks/useApi';
import { StatCard, Card, LoadingSpinner, ErrorMessage, PageHeader } from '../components/ui';
import ClassDistributionChart from '../components/charts/ClassDistributionChart';

export default function Dataset() {
  const { data: dataset, loading, error, refetch } = useApi(getDatasetStats);

  if (loading) return <LoadingSpinner message="Loading dataset information..." />;
  if (error) return <ErrorMessage message={error} onRetry={refetch} />;

  return (
    <div>
      <PageHeader
        title="Dataset"
        subtitle="CICIDS2017 network intrusion detection dataset overview"
      />

      <div className="mb-8 grid gap-6 lg:grid-cols-3">
        <Card title="Dataset Information">
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between">
              <dt className="text-gray-500">Dataset</dt>
              <dd className="font-medium text-white">{dataset.name}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Source</dt>
              <dd className="text-right text-gray-300">{dataset.source}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Features</dt>
              <dd className="font-mono text-gray-300">{dataset.featureCount} columns</dd>
            </div>
          </dl>
        </Card>

        <Card title="Record Statistics" className="lg:col-span-2">
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
            <StatCard label="Total Records" value={dataset.totalRecords.toLocaleString()} />
            <StatCard label="Classes" value={dataset.numClasses} />
            <StatCard label="Benign Records" value={dataset.benignRecords.toLocaleString()} variant="success" />
            <StatCard label="Attack Records" value={dataset.attackRecords.toLocaleString()} variant="warning" />
            <StatCard label="Most Frequent Attack" value={dataset.mostFrequentAttack} variant="accent" />
            <StatCard label="Least Frequent Attack" value={dataset.leastFrequentAttack} />
          </div>
        </Card>
      </div>

      <Card title="CSV Sources" subtitle="Eight source files in the downloaded dataset" className="mb-8">
        <div className="grid gap-2 sm:grid-cols-2">
          {dataset.csvSources.map((source, i) => (
            <div
              key={source}
              className="flex items-center gap-3 rounded border border-surface-border bg-surface-raised px-4 py-2.5"
            >
              <span className="flex h-6 w-6 items-center justify-center rounded bg-accent/10 text-xs font-mono text-accent">
                {i + 1}
              </span>
              <span className="truncate font-mono text-xs text-gray-300">{source}</span>
            </div>
          ))}
        </div>
      </Card>

      <Card
        title="Class Distribution"
        subtitle="CICIDS2017 contains labeled network-flow records representing benign traffic and multiple attack categories."
        className="mb-8"
      >
        <ClassDistributionChart data={dataset.classDistribution} />
      </Card>

      <div className="rounded-lg border border-surface-border bg-surface-raised px-5 py-4">
        <p className="text-sm leading-relaxed text-gray-400">
          CICIDS2017 contains labeled network-flow records representing benign traffic and multiple attack categories.
          In the federated learning setup, these records are partitioned across simulated clients with intentionally
          heterogeneous (non-IID) class distributions to evaluate adaptive aggregation and local data balancing strategies.
        </p>
      </div>
    </div>
  );
}
