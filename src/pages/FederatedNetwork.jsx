import { Lock, Shield } from 'lucide-react';
import { getClients } from '../services/api';
import { useApi } from '../hooks/useApi';
import { Card, LoadingSpinner, ErrorMessage, PageHeader, DemoBadge } from '../components/ui';
import { NetworkNode } from '../components/ClientCard';

export default function FederatedNetwork() {
  const { data: clients, loading, error, refetch } = useApi(getClients);

  if (loading) return <LoadingSpinner message="Loading network topology..." />;
  if (error) return <ErrorMessage message={error} onRetry={refetch} />;

  return (
    <div>
      <PageHeader
        title="Federated Network"
        subtitle="Visual topology of the federated learning infrastructure"
        badge="Simulation"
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
                  const positions = [
                    { x1: '50%', y1: '35%', x2: '15%', y2: '75%' },
                    { x1: '50%', y1: '35%', x2: '38%', y2: '75%' },
                    { x1: '50%', y1: '35%', x2: '62%', y2: '75%' },
                    { x1: '50%', y1: '35%', x2: '85%', y2: '75%' },
                  ];
                  const pos = positions[i];
                  return (
                    <line
                      key={i}
                      x1={pos.x1}
                      y1={pos.y1}
                      x2={pos.x2}
                      y2={pos.y2}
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
                    data={{
                      modelStatus: 'Aggregating',
                      lastUpdate: 'Round 12',
                    }}
                  />
                </div>

                <div className="grid w-full grid-cols-2 gap-4 md:grid-cols-4">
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
                <dt className="text-gray-500">Active Clients</dt>
                <dd className="font-mono text-accent-green">{clients.filter((c) => c.status === 'online').length} / {clients.length}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Current Round</dt>
                <dd className="font-mono text-white">12</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Protocol</dt>
                <dd className="text-gray-300">Flower (planned)</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Aggregation</dt>
                <dd className="text-gray-300">Adaptive (proposed)</dd>
              </div>
            </dl>
            <div className="mt-4">
              <DemoBadge label="Awaiting backend integration" />
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
