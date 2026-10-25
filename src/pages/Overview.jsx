import { Users, RefreshCw, Target, Crosshair, ShieldAlert } from 'lucide-react';
import { getDashboardStats, getClients } from '../services/api';
import { useApi } from '../hooks/useApi';
import { StatCard, Card, LoadingSpinner, ErrorMessage, PageHeader } from '../components/ui';
import PerformanceLineChart from '../components/charts/PerformanceLineChart';
import ClientStatusCard from '../components/ClientCard';
import PipelineVisualization from '../components/PipelineVisualization';

export default function Overview() {
  const { data: stats, loading: statsLoading, error: statsError, refetch: refetchStats } = useApi(getDashboardStats);
  const { data: clients, loading: clientsLoading, error: clientsError, refetch: refetchClients } = useApi(getClients);

  if (statsLoading || clientsLoading) return <LoadingSpinner message="Loading dashboard..." />;
  if (statsError) return <ErrorMessage message={statsError} onRetry={refetchStats} />;
  if (clientsError) return <ErrorMessage message={clientsError} onRetry={refetchClients} />;

  return (
    <div>
      <PageHeader
        title="Federated Intrusion Detection System"
        subtitle="Privacy-Preserving Network Security under Non-IID Data"
        badge="Prototype — Simulated Data"
      />

      <div className="mb-8 grid grid-cols-2 gap-4 lg:grid-cols-5">
        <StatCard label="Connected Clients" value={stats.connectedClients} icon={Users} variant="accent" />
        <StatCard label="Communication Round" value={stats.communicationRound} icon={RefreshCw} />
        <StatCard
          label="Global Model Accuracy"
          value={`${(stats.globalAccuracy * 100).toFixed(1)}`}
          suffix="%"
          icon={Target}
          variant="success"
        />
        <StatCard
          label="Global F1 Score"
          value={`${(stats.globalF1 * 100).toFixed(1)}`}
          suffix="%"
          icon={Crosshair}
          variant="success"
        />
        <StatCard label="Detected Attacks" value={stats.detectedAttacks.toLocaleString()} icon={ShieldAlert} variant="warning" />
      </div>

      <div className="mb-8 grid gap-6 lg:grid-cols-3">
        <Card title="Global Model Performance" subtitle="Metrics over communication rounds (prototype)" className="lg:col-span-2">
          <PerformanceLineChart data={stats.performanceOverRounds} />
        </Card>

        <Card title="Federated Learning Pipeline" subtitle={`Current round: ${stats.communicationRound}`}>
          <PipelineVisualization currentRound={stats.communicationRound} />
        </Card>
      </div>

      <Card title="Client Status" subtitle="Heterogeneous client environments (simulated)">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {clients.map((client) => (
            <ClientStatusCard key={client.id} client={client} />
          ))}
        </div>
      </Card>
    </div>
  );
}
