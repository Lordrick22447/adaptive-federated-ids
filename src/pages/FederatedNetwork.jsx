import { Lock, Shield } from 'lucide-react';
import { getClients } from '../services/api';
import { useApi } from '../hooks/useApi';
import { Card, LoadingSpinner, ErrorMessage, PageHeader, DemoBadge } from '../components/ui';
import { NetworkNode } from '../components/ClientCard';

export default function FederatedNetwork() {
  const { data, loading, error, refetch } = useApi(getClients);

  if (loading) return <LoadingSpinner message="Loading network topology..." />;
  if (error) return <ErrorMessage message={error} onRetry={refetch} />;

  const clients = data.clients;

  return (
    <div>
      <PageHeader
        title="Federated Network"
        subtitle="Visual topology of the federated learning infrastructure"
        badge="Earlier experiment, different test set"
      />

      <div className="mb-6 rounded-lg border border-accent-green/20 bg-accent-green/5 px-4 py-3">
        <div className="flex items-center gap-2">
          <Lock size={16} className="text-accent-green" />
          <span className="text-sm font-medium text-accent-green">Raw traffic remains local</span>
        </div>
        <p className="mt-1 text-xs text-gray-400">
          Clients train locally using their private network traffic and share model updates rather than raw traffic data.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <Card title="Network Topology" subtitle="Server-client federated architecture">
            <div className="relative mx-auto max-w-2xl py-8">
              {/* Connection lines */}
              <svg className="pointer-events-none absolute inset-0 h-full w-full" style={{ zIndex: 0 }}>
                {clients.map((_, i) => {
                  const x2 = `${((i + 0.5) / clients.length) * 100}%`;
                  return (
                    <line
                      key={i}
                      x1="50%"
                      y1="35%"
                      x2={x2}
                      y2="75%"
                      stroke="#3b82f6"
                      strokeWidth="1"
                      strokeDasharray="6 4"
                      opacity="0.35"
                      className="animate-pulse-slow"
                    />
                  );
                })}
              </svg>

              <div className="relative flex flex-col items-center gap-16" style={{ zIndex: 1 }}>
                <div className="w-64">
                  <NetworkNode
                    type="server"
                    label="FEDERATED SERVER"
                    isCenter
                    data={{ modelStatus: 'Offline results (saved artifacts)' }}
                  />
                </div>

                <div
                  className="grid w-full gap-3"
                  style={{ gridTemplateColumns: `repeat(${clients.length}, minmax(0, 1fr))` }}
                >
                  {clients.map((client) => (
                    <NetworkNode
                      key={client.id}
                      type="client"
                      label={client.name}
                      data={client}
                    />
                  ))}
                </div>
              </div>
            </div>
          </Card>
        </div>

        <div className="space-y-6">
          <Card title="Privacy Model">
            <div className="space-y-4">
              <div className="flex items-start gap-3">
                <div className="rounded bg-accent/10 p-2 text-accent">
                  <Shield size={18} />
                </div>
                <div>
                  <p className="text-sm font-medium text-white">Local-Only Data</p>
                  <p className="mt-1 text-xs leading-relaxed text-gray-400">
                    Network flow records never leave the client environment. Only model weight updates are transmitted.
                  </p>
                </div>
              </div>
              <div className="flex items-start gap-3">
                <div className="rounded bg-accent-green/10 p-2 text-accent-green">
                  <Lock size={18} />
                </div>
                <div>
                  <p className="text-sm font-medium text-white">Update-Only Communication</p>
                  <p className="mt-1 text-xs leading-relaxed text-gray-400">
                    The server receives aggregated gradients, not raw packets or feature vectors from individual flows.
                  </p>
                </div>
              </div>
            </div>
          </Card>

          <Card title="Communication Status">
            <dl className="space-y-3 text-sm">
              <div className="flex justify-between">
                <dt className="text-gray-500">Simulated Clients</dt>
                <dd className="font-mono text-accent-green">{clients.length}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Live Round</dt>
                <dd className="text-gray-400">None (offline results)</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Flower</dt>
                <dd className="text-gray-300">{data.flower}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Aggregation</dt>
                <dd className="text-gray-300">FedAvg, quality-aware</dd>
              </div>
            </dl>
            <div className="mt-4">
              <DemoBadge label={data.mock ? 'Mock data (development)' : 'From saved artifacts'} />
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
