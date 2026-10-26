import { Users, RefreshCw, Target, Crosshair, ShieldAlert } from 'lucide-react';
import { getDashboardStats, getClients } from '../services/api';
import { useApi } from '../hooks/useApi';
import { StatCard, Card, LoadingSpinner, ErrorMessage, PageHeader } from '../components/ui';
import PerformanceLineChart from '../components/charts/PerformanceLineChart';
import ClientStatusCard from '../components/ClientCard';
import PipelineVisualization from '../components/PipelineVisualization';
import { pct, text, NA } from '../utils/format';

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
        badge={stats.mock ? 'Mock data (development)' : 'Saved experiment artifacts'}
      />

      <div className="mb-8 grid grid-cols-2 gap-4 lg:grid-cols-5">
        <StatCard label="Simulated Clients" value={text(stats.simulatedClients)} icon={Users} variant="accent" />
        <StatCard label="Saved FedAvg Rounds" value={stats.performanceOverRounds.length || NA} icon={RefreshCw} />
        <StatCard label="Global Model Accuracy" value={pct(stats.globalAccuracy)} icon={Target} variant="success" />
        <StatCard label="Global Weighted F1" value={pct(stats.globalF1)} icon={Crosshair} variant="success" />
        <StatCard label="Global Macro F1" value={pct(stats.globalMacroF1)} icon={ShieldAlert} variant="warning" />
      </div>

      <div className="mb-8 grid gap-6 lg:grid-cols-3">
        <Card
          title="Global Model Performance"
          subtitle={`${text(stats.performanceOverRoundsMethod)} — metrics per saved round`}
          className="lg:col-span-2"
        >
          <PerformanceLineChart data={stats.performanceOverRounds} />
        </Card>

        <Card title="Federated Learning Pipeline" subtitle="Saved offline results; no live round. Flower: Integrated (simulation)">
          <PipelineVisualization />
        </Card>
      </div>

      <Card title="Client Status" subtitle="Simulated non-IID clients — aggregation weights from the non-IID experiment">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {clients.clients.map((client) => (
            <ClientStatusCard key={client.id} client={client} />
          ))}
        </div>
      </Card>
    </div>
  );
}
