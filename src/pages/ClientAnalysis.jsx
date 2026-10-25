import { useState } from 'react';
import { getClients, getClientDetails } from '../services/api';
import { useApi } from '../hooks/useApi';
import { Card, StatCard, LoadingSpinner, ErrorMessage, PageHeader, Badge } from '../components/ui';
import ClassDistributionChart from '../components/charts/ClassDistributionChart';

export default function ClientAnalysis() {
  const { data: clients, loading: clientsLoading, error: clientsError, refetch } = useApi(getClients);
  const [selectedId, setSelectedId] = useState('client-01');

  const { data: details, loading: detailsLoading, error: detailsError } = useApi(
    () => getClientDetails(selectedId),
    [selectedId]
  );

  if (clientsLoading) return <LoadingSpinner message="Loading clients..." />;
  if (clientsError) return <ErrorMessage message={clientsError} onRetry={refetch} />;

  return (
    <div>
      <PageHeader
        title="Client Analysis"
        subtitle="Non-IID data distribution and local model performance per client"
        badge="Simulated Client Data"
      />

      <div className="mb-6 flex flex-wrap gap-2">
        {clients.map((client) => (
          <button
            key={client.id}
            onClick={() => setSelectedId(client.id)}
            className={`rounded-lg border px-4 py-2.5 text-sm transition-colors ${
              selectedId === client.id
                ? 'border-accent bg-accent/10 font-medium text-accent'
                : 'border-surface-border bg-surface-card text-gray-400 hover:border-gray-600 hover:text-gray-200'
            }`}
          >
            {client.name}
            <span className="ml-2 text-xs opacity-60">{client.dataProfile}</span>
          </button>
        ))}
      </div>

      {detailsLoading && <LoadingSpinner message="Loading client details..." />}
      {detailsError && <ErrorMessage message={detailsError} />}
      {details && !detailsLoading && (
        <>
          <div className="mb-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard label="Samples" value={details.samples.toLocaleString()} />
            <StatCard label="Benign" value={`${details.benignPercent}%`} variant="success" />
            <StatCard label="Attack" value={`${details.attackPercent}%`} variant="warning" />
            <StatCard label="Dominant Attack" value={details.dominantAttackType} variant="accent" />
          </div>

          <div className="mb-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard label="Local Accuracy" value={`${(details.localAccuracy * 100).toFixed(1)}%`} variant="success" />
            <StatCard label="Local Precision" value={`${(details.localPrecision * 100).toFixed(1)}%`} />
            <StatCard label="Local Recall" value={`${(details.localRecall * 100).toFixed(1)}%`} />
            <StatCard label="Local F1" value={`${(details.localF1 * 100).toFixed(1)}%`} variant="accent" />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Class Distribution" subtitle={`${details.name} — prototype distribution`}>
              <ClassDistributionChart data={details.classDistribution} horizontal />
            </Card>

            <Card title="Data Heterogeneity Profile">
              <div className="space-y-4">
                <div>
                  <div className="mb-2 flex justify-between text-xs">
                    <span className="text-gray-400">Benign Traffic</span>
                    <span className="text-accent-green">{details.benignPercent}%</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-surface-raised">
                    <div className="h-full rounded-full bg-accent-green" style={{ width: `${details.benignPercent}%` }} />
                  </div>
                </div>
                <div>
                  <div className="mb-2 flex justify-between text-xs">
                    <span className="text-gray-400">Attack Traffic</span>
                    <span className="text-accent-amber">{details.attackPercent}%</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-surface-raised">
                    <div className="h-full rounded-full bg-accent-amber" style={{ width: `${details.attackPercent}%` }} />
                  </div>
                </div>

                <div className="mt-6 rounded border border-surface-border bg-surface-raised p-4">
                  <p className="text-xs text-gray-400">
                    This client represents a <Badge variant="prototype">{details.dominantAttackType}</Badge>-dominated
                    non-IID environment. Local data balancing techniques will be applied during federated training
                    to mitigate class imbalance effects.
                  </p>
                </div>
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
