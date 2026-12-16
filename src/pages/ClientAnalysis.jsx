import { useState } from 'react';
import { getClients, getClientDetails } from '../services/api';
import { useApi } from '../hooks/useApi';
import { Card, StatCard, LoadingSpinner, ErrorMessage, PageHeader, Badge } from '../components/ui';
import ClassDistributionChart from '../components/charts/ClassDistributionChart';
import { count, fixed, pct, text, NA } from '../utils/format';

// benignPercent/attackPercent are already 0–100.
const percentText = (v) => (typeof v === 'number' ? `${v}%` : NA);

export default function ClientAnalysis() {
  const { data: clientsData, loading: clientsLoading, error: clientsError, refetch } = useApi(getClients);
  const [pickedId, setSelectedId] = useState(null);
  const clients = clientsData?.clients ?? [];
  const selectedId = pickedId ?? clients[0]?.id ?? null;

  const { data: details, loading: detailsLoading, error: detailsError } = useApi(
    () => (selectedId ? getClientDetails(selectedId) : Promise.resolve(null)),
    [selectedId]
  );

  if (clientsLoading) return <LoadingSpinner message="Loading clients..." />;
  if (clientsError) return <ErrorMessage message={clientsError} onRetry={refetch} />;

  return (
    <div>
      <PageHeader
        title="Client Analysis"
        subtitle="Non-IID data distribution and local model performance per client"
        badge="Earlier experiment, different test set"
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
            <StatCard label="Samples" value={count(details.samples)} />
            <StatCard label="Benign" value={percentText(details.benignPercent)} variant="success" />
            <StatCard label="Attack" value={percentText(details.attackPercent)} variant="warning" />
            <StatCard label="Dominant Attack" value={text(details.dominantAttackType)} variant="accent" />
          </div>

          <div className="mb-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard label="Local Validation Macro F1" value={pct(details.localValidationMacroF1)} variant="success" />
            <StatCard label="Local Validation Loss" value={fixed(details.localValidationLoss)} />
            <StatCard label="FedAvg Weight" value={fixed(details.fedavgWeight, 3)} />
            <StatCard label="Quality-aware Weight" value={fixed(details.qualityAwareWeight, 3)} variant="accent" />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Class Distribution" subtitle={`${details.name} — non-IID partition`}>
              <ClassDistributionChart data={details.classDistribution} horizontal />
            </Card>

            <Card title="Data Heterogeneity Profile">
              <div className="space-y-4">
                <div>
                  <div className="mb-2 flex justify-between text-xs">
                    <span className="text-gray-400">Benign Traffic</span>
                    <span className="text-accent-green">{percentText(details.benignPercent)}</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-surface-raised">
                    <div className="h-full rounded-full bg-accent-green" style={{ width: `${details.benignPercent ?? 0}%` }} />
                  </div>
                </div>
                <div>
                  <div className="mb-2 flex justify-between text-xs">
                    <span className="text-gray-400">Attack Traffic</span>
                    <span className="text-accent-amber">{percentText(details.attackPercent)}</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-surface-raised">
                    <div className="h-full rounded-full bg-accent-amber" style={{ width: `${details.attackPercent ?? 0}%` }} />
                  </div>
                </div>

                <div className="mt-6 rounded border border-surface-border bg-surface-raised p-4">
                  <p className="text-xs text-gray-400">
                    This client represents a <Badge variant="prototype">{text(details.dominantAttackType)}</Badge>-dominated
                    non-IID environment. Quality-aware aggregation weights each client&apos;s update by combining its
                    local validation performance with its training sample count.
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
