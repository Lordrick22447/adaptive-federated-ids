import { Users, RefreshCw, Target, Crosshair, ShieldAlert } from 'lucide-react';
import { getControlledSummary, getClients } from '../services/api';
import { useApi } from '../hooks/useApi';
import { StatCard, Card, LoadingSpinner, ErrorMessage, PageHeader } from '../components/ui';
import PerformanceLineChart from '../components/charts/PerformanceLineChart';
import ClientStatusCard from '../components/ClientCard';
import PipelineVisualization from '../components/PipelineVisualization';
import { EARLIER_LABEL, meanStd, setupText } from '../components/ControlledSummary';
import { text } from '../utils/format';

export default function Overview() {
  const { data: summary, loading: summaryLoading, error: summaryError, refetch: refetchSummary } = useApi(getControlledSummary);
  const { data: clients, loading: clientsLoading, error: clientsError, refetch: refetchClients } = useApi(getClients);

  if (summaryLoading || clientsLoading) return <LoadingSpinner message="Loading dashboard..." />;
  if (summaryError) return <ErrorMessage message={summaryError} onRetry={refetchSummary} />;

  const fedavg = summary.strategies.fedavg;
  const quality = summary.strategies.quality_aware;
  const centralised = summary.centralised;
  const curve = fedavg.roundMeans.map((r) => ({
    round: r.round, accuracy: r.accuracy, f1: r.weightedF1, macroF1: r.macroF1,
  }));

  return (
    <div>
      <PageHeader
        title="Federated Intrusion Detection System"
        subtitle="Privacy-Preserving Network Security under Non-IID Data"
        badge="Flower controlled runs"
      />

      <p className="mb-4 text-xs text-gray-500">
        {setupText(summary)}. {summary.note}
      </p>

      <div className="mb-8 grid grid-cols-2 gap-4 lg:grid-cols-5">
        <StatCard label="Simulated Clients" value={text(summary.config['num-clients'])} icon={Users} variant="accent" />
        <StatCard label="Federated Rounds" value={text(summary.config.rounds)} icon={RefreshCw} />
        <StatCard
          label="FedAvg Macro F1"
          value={meanStd(fedavg.macroF1)}
          trend={`Accuracy ${meanStd(fedavg.accuracy)}`}
          icon={Target}
          variant="success"
        />
        <StatCard
          label="Quality-aware Macro F1"
          value={meanStd(quality.macroF1)}
          trend={`Accuracy ${meanStd(quality.accuracy)}`}
          icon={Crosshair}
          variant="success"
        />
        <StatCard
          label="Centralised Baseline Macro F1"
          value={centralised ? meanStd(centralised.macroF1) : 'No matching runs'}
          trend={centralised ? `Accuracy ${meanStd(centralised.accuracy)}` : undefined}
          icon={ShieldAlert}
          variant="warning"
        />
      </div>

      <div className="mb-8 grid gap-6 lg:grid-cols-3">
        <Card
          title="Global Model Performance"
          subtitle={`FedAvg, mean of ${fedavg.n} seeds — test metrics after each round (round 0 = initial model)`}
          className="lg:col-span-2"
        >
          <PerformanceLineChart data={curve} domain={[0, 1]} />
        </Card>

        <Card title="Federated Learning Pipeline" subtitle="Saved offline results; no live round. Flower: Integrated (simulation)">
          <PipelineVisualization />
        </Card>
      </div>

      <Card title="Client Status" subtitle={`${EARLIER_LABEL}: non-IID clients and aggregation weights from the older artifacts/ experiment`}>
        {clientsError && <ErrorMessage message={clientsError} onRetry={refetchClients} />}
        {clients && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {clients.clients.map((client) => (
              <ClientStatusCard key={client.id} client={client} />
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
