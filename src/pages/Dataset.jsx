import { getDatasetStats } from '../services/api';
import { useApi } from '../hooks/useApi';
import { StatCard, Card, LoadingSpinner, ErrorMessage, PageHeader } from '../components/ui';
import ClassDistributionChart from '../components/charts/ClassDistributionChart';
import { count, text } from '../utils/format';

export default function Dataset() {
  const { data: dataset, loading, error, refetch } = useApi(getDatasetStats);

  if (loading) return <LoadingSpinner message="Loading dataset information..." />;
  if (error) return <ErrorMessage message={error} onRetry={refetch} />;

  return (
    <div>
      <PageHeader
        title="Dataset"
        subtitle="Network-flow data used in the saved experiments"
        badge={dataset.mock ? 'Mock data (development)' : 'Earlier experiment, different test set'}
      />

      <div className="mb-8 grid gap-6 lg:grid-cols-3">
        <Card title="Dataset Information">
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between">
              <dt className="text-gray-500">Dataset</dt>
              <dd className="font-medium text-white">{text(dataset.name)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Model Input Features</dt>
              <dd className="font-mono text-gray-300">{text(dataset.featureCount)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Centralised Sample Size</dt>
              <dd className="font-mono text-gray-300">{count(dataset.centralisedSampleSize)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Random Seed</dt>
              <dd className="font-mono text-gray-300">{text(dataset.randomSeed)}</dd>
            </div>
          </dl>
        </Card>

        <Card title="Record Statistics" subtitle={text(dataset.classDistributionSource)} className="lg:col-span-2">
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
            <StatCard label="Partition Records" value={count(dataset.partitionRecords)} />
            <StatCard label="Classes" value={text(dataset.numClasses)} />
            <StatCard label="Benign Records" value={count(dataset.benignRecords)} variant="success" />
            <StatCard label="Attack Records" value={count(dataset.attackRecords)} variant="warning" />
            <StatCard label="Most Frequent Attack" value={text(dataset.mostFrequentAttack)} variant="accent" />
            <StatCard label="Least Frequent Attack" value={text(dataset.leastFrequentAttack)} />
          </div>
        </Card>
      </div>

      {dataset.csvSources?.length > 0 && (
        <Card title="CSV Sources" className="mb-8">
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
      )}

      <Card title="Class Distribution" subtitle={text(dataset.classDistributionSource)} className="mb-8">
        <ClassDistributionChart data={dataset.classDistribution ?? []} />
      </Card>

      {dataset.testClassSupport?.length > 0 && (
        <Card title="Test Set Class Support" subtitle="Samples per class in the held-out test set" className="mb-8">
          <ClassDistributionChart data={dataset.testClassSupport} />
        </Card>
      )}

      <div className="rounded-lg border border-surface-border bg-surface-raised px-5 py-4">
        <p className="text-sm leading-relaxed text-gray-400">
          Records are partitioned across five simulated clients with intentionally heterogeneous (non-IID) class
          distributions to evaluate FedAvg against quality-aware aggregation.
        </p>
      </div>
    </div>
  );
}
