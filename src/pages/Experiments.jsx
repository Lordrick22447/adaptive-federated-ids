import { useEffect, useState } from 'react';
import {
  getControlledSummary, getExperimentResults, getFlowerRuns, getLiveSimulation, getLiveSimulationRun,
  startLiveSimulation,
} from '../services/api';
import ControlledSummaryTable, { EARLIER_LABEL, setupText } from '../components/ControlledSummary';
import { useApi } from '../hooks/useApi';
import { Card, LoadingSpinner, ErrorMessage, PageHeader, DemoBadge } from '../components/ui';
import { ExperimentComparisonChart } from '../components/charts/ExperimentBarChart';
import { pct, text } from '../utils/format';

const METRICS = [
  { key: 'accuracy', label: 'Accuracy', percent: true },
  { key: 'precision', label: 'Weighted Precision', percent: true },
  { key: 'recall', label: 'Weighted Recall', percent: true },
  { key: 'f1', label: 'Weighted F1', percent: true },
  { key: 'macroF1', label: 'Macro F1', percent: true },
  { key: 'communicationRounds', label: 'Rounds', percent: false },
];

const SUMMARY_METRICS = [
  { key: 'accuracy', label: 'Accuracy' },
  { key: 'macro_f1', label: 'Macro F1' },
  { key: 'weighted_f1', label: 'Weighted F1' },
];

const meanStd = (s) =>
  typeof s?.mean === 'number' && typeof s?.std === 'number'
    ? `${pct(s.mean, 2)} ± ${(s.std * 100).toFixed(2)}`
    : 'Unavailable';

const STRATEGY_LABELS = { fedavg: 'FedAvg', quality_aware: 'Quality-aware' };

const STRATEGY_ORDER = { fedavg: 0, quality_aware: 1 };

// Per-client training data: a fraction of each partition, a fixed row cap, or all rows.
const trainRowsText = (config) => {
  const fraction = config['train-fraction'];
  if (typeof fraction === 'number' && fraction > 0) return `${(fraction * 100).toFixed(fraction < 0.01 ? 1 : 0)}% of partition`;
  if (config['max-train-rows'] === 0) return 'all';
  return text(config['max-train-rows']);
};

// Controlled runs grouped so each seed's FedAvg / quality-aware pair sits together.
const byPair = (a, b) =>
  (a.config.seed ?? 0) - (b.config.seed ?? 0)
  || (STRATEGY_ORDER[a.strategy] ?? 9) - (STRATEGY_ORDER[b.strategy] ?? 9)
  || a.id.localeCompare(b.id);

function RunsTable({ runs }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-surface-border text-left text-xs text-gray-500">
            <th className="pb-3 pr-4 font-medium">Seed</th>
            <th className="pb-3 pr-4 font-medium">Strategy</th>
            <th className="pb-3 pr-4 font-medium">Rounds</th>
            <th className="pb-3 pr-4 font-medium">Train data / client</th>
            <th className="pb-3 pr-4 font-medium">Test rows</th>
            <th className="pb-3 pr-4 font-medium">Accuracy</th>
            <th className="pb-3 pr-4 font-medium">Macro F1</th>
            <th className="pb-3 pr-4 font-medium">Weighted F1</th>
            <th className="pb-3 pr-4 font-medium">Run folder</th>
          </tr>
        </thead>
        <tbody>
          {runs.map((run) => (
            <tr key={run.id} className="border-b border-surface-border/50">
              <td className="py-3 pr-4 font-mono text-gray-300">{text(run.config.seed)}</td>
              <td className="py-3 pr-4 font-medium text-white">{STRATEGY_LABELS[run.strategy] ?? text(run.strategy)}</td>
              <td className="py-3 pr-4 font-mono text-gray-300">{text(run.config.rounds)}</td>
              <td className="py-3 pr-4 font-mono text-gray-300">{trainRowsText(run.config)}</td>
              <td className="py-3 pr-4 font-mono text-gray-300">{text(run.final.testRows)}</td>
              <td className="py-3 pr-4 font-mono text-gray-300">{pct(run.final.accuracy)}</td>
              <td className="py-3 pr-4 font-mono text-gray-300">{pct(run.final.macroF1)}</td>
              <td className="py-3 pr-4 font-mono text-gray-300">{pct(run.final.weightedF1)}</td>
              <td className="py-3 pr-4 font-mono text-xs text-gray-500">{run.id}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const POLL_MS = 2000;
const STATE_STYLES = { running: 'text-accent-amber', completed: 'text-accent-green', failed: 'text-accent-red' };

// Starts a short real Flower simulation on the backend and polls its actual status.
function LiveSimulationCard() {
  const [info, setInfo] = useState(null); // { settings, strategies }
  const [run, setRun] = useState(null);
  const [strategy, setStrategy] = useState('fedavg');
  const [error, setError] = useState(null);
  const [starting, setStarting] = useState(false);

  useEffect(() => {
    getLiveSimulation()
      .then((d) => { setInfo(d); setRun(d.run); })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (run?.state !== 'running') return undefined;
    const timer = setInterval(() => {
      getLiveSimulationRun(run.runId).then(setRun).catch((e) => setError(e.message));
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [run?.runId, run?.state]);

  const handleStart = async () => {
    setStarting(true);
    setError(null);
    try {
      setRun(await startLiveSimulation(strategy));
    } catch (e) {
      setError(e.message);
    } finally {
      setStarting(false);
    }
  };

  const running = run?.state === 'running';
  const s = info?.settings;

  return (
    <Card
      title="Live Flower Simulation"
      subtitle="Runs a short real simulation now: 5 clients train locally, the server aggregates and evaluates each round"
      className="mt-8"
    >
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <div>
          <label className="mb-1.5 block text-xs text-gray-500">Strategy</label>
          <select
            value={strategy}
            onChange={(e) => setStrategy(e.target.value)}
            disabled={running || starting || !info}
            className="rounded border border-surface-border bg-surface-raised px-3 py-2 text-sm text-white outline-none focus:border-accent/50"
          >
            {(info?.strategies ?? ['fedavg', 'quality_aware']).map((k) => (
              <option key={k} value={k}>{STRATEGY_LABELS[k] ?? k}</option>
            ))}
          </select>
        </div>
        <button
          onClick={handleStart}
          disabled={running || starting || !info}
          className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-accent-muted disabled:opacity-50"
        >
          {starting ? 'Starting...' : running ? 'Simulation running...' : 'Start Simulation'}
        </button>
        {s && (
          <span className="text-xs text-gray-500">
            Fixed demo settings: {s.rounds} rounds, {(s['train-fraction'] * 100).toFixed(0)}% of each client&apos;s
            partition, {s['max-test-rows'].toLocaleString()} test rows, seed {s.seed}. Short demo run, not a research result.
          </span>
        )}
      </div>

      {error && <p className="mb-4 break-words text-sm text-accent-red">{error}</p>}

      {run && (
        <div className="space-y-4">
          <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
            <div>
              <dt className="text-xs text-gray-500">Status</dt>
              <dd className={`font-medium capitalize ${STATE_STYLES[run.state] ?? 'text-gray-300'}`}>{run.state}</dd>
            </div>
            <div>
              <dt className="text-xs text-gray-500">Strategy</dt>
              <dd className="text-gray-300">{STRATEGY_LABELS[run.strategy] ?? run.strategy}</dd>
            </div>
            <div>
              <dt className="text-xs text-gray-500">Rounds evaluated</dt>
              <dd className="font-mono text-gray-300">
                {run.completedRounds} / {run.totalRounds}
                {running && run.currentRound != null && <span className="ml-2 text-xs text-gray-500">(training round {run.currentRound})</span>}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-gray-500">Elapsed</dt>
              <dd className="font-mono text-gray-300">{run.elapsedSeconds}s</dd>
            </div>
          </dl>

          {running && run.rounds.length === 0 && (
            <p className="text-xs text-gray-500">Starting Ray and the five clients; metrics appear after each round is evaluated.</p>
          )}

          {run.rounds.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-surface-border text-left text-xs text-gray-500">
                    <th className="pb-3 pr-4 font-medium">Round</th>
                    <th className="pb-3 pr-4 font-medium">Test rows</th>
                    <th className="pb-3 pr-4 font-medium">Loss</th>
                    <th className="pb-3 pr-4 font-medium">Accuracy</th>
                    <th className="pb-3 pr-4 font-medium">Macro F1</th>
                    <th className="pb-3 pr-4 font-medium">Weighted F1</th>
                  </tr>
                </thead>
                <tbody>
                  {run.rounds.map((r) => (
                    <tr key={r.round} className="border-b border-surface-border/50">
                      <td className="py-2 pr-4 font-mono text-gray-300">{r.round === 0 ? '0 (initial model)' : r.round}</td>
                      <td className="py-2 pr-4 font-mono text-gray-300">{text(r.testRows)}</td>
                      <td className="py-2 pr-4 font-mono text-gray-300">{r.loss.toFixed(4)}</td>
                      <td className="py-2 pr-4 font-mono text-gray-300">{pct(r.accuracy)}</td>
                      <td className="py-2 pr-4 font-mono text-gray-300">{pct(r.macroF1)}</td>
                      <td className="py-2 pr-4 font-mono text-gray-300">{pct(r.weightedF1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {run.state === 'failed' && run.error && (
            <div className="rounded border border-accent-red/30 bg-accent-red/10 p-3 text-xs">
              <p className="text-accent-red">{run.error.message}</p>
              {run.error.logTail && <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap text-gray-400">{run.error.logTail}</pre>}
            </div>
          )}

          {run.state === 'completed' && run.runFolder && (
            <p className="text-xs text-gray-500">Saved to f1/{run.runFolder.replace(/\\/g, '/')}</p>
          )}
        </div>
      )}
    </Card>
  );
}

// Loaded separately so a missing f1/runs folder never breaks the rest of the page.
function FlowerRunsCard() {
  const { data, loading, error } = useApi(getFlowerRuns);
  const runs = data?.runs ?? [];
  const multiRound = runs.filter((r) => r.kind !== 'smoke').sort(byPair);
  const smoke = runs.filter((r) => r.kind === 'smoke');

  return (
    <Card
      title="Flower Simulation Runs"
      subtitle="FedAvg vs. quality-aware aggregation — final-round server evaluation from f1/runs"
      className="mt-8"
    >
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <DemoBadge label="Preliminary results" />
        <span className="text-xs text-gray-400">
          {data?.note ?? 'Smoke tests verify the pipeline; they are not research conclusions.'}
        </span>
      </div>

      {loading && <LoadingSpinner message="Loading Flower runs..." />}
      {error && <p className="text-sm text-accent-red">{error}</p>}
      {data && runs.length === 0 && <p className="text-sm text-gray-500">No completed Flower runs found.</p>}

      {multiRound.length > 0 && (
        <div className="mb-8">
          <h3 className="mb-1 text-sm font-medium text-white">Controlled runs</h3>
          <p className="mb-3 text-xs text-gray-500">
            Multi-round runs, paired by seed (identical client and test rows within each pair).
            {multiRound.some((r) => r.kind === 'subset') && ' Subset scale: per-client fractions and a fixed test subset, not the full dataset.'}
          </p>
          <RunsTable runs={multiRound} />
        </div>
      )}

      {smoke.length > 0 && (
        <div>
          <h3 className="mb-1 text-sm font-medium text-white">Smoke tests</h3>
          <p className="mb-3 text-xs text-gray-500">Single-round pipeline checks on tiny subsets. Not comparable with the controlled runs.</p>
          <RunsTable runs={smoke} />
        </div>
      )}
    </Card>
  );
}

// Headline comparison from the Flower controlled runs and the matched centralised baseline.
function ControlledSummaryCard() {
  const { data, loading, error } = useApi(getControlledSummary);
  return (
    <Card title="Controlled Experiment Summary" subtitle={data ? setupText(data) : 'Flower controlled runs and matched centralised baseline'} className="mb-8">
      {loading && <LoadingSpinner message="Loading controlled runs..." />}
      {error && <p className="text-sm text-accent-red">{error}</p>}
      {data && (
        <>
          <ControlledSummaryTable summary={data} />
          <p className="mt-2 text-xs text-gray-500">{data.note}</p>
        </>
      )}
    </Card>
  );
}

export default function Experiments() {
  const { data, loading, error, refetch } = useApi(getExperimentResults);

  if (loading) return <LoadingSpinner message="Loading experiment results..." />;
  if (error) return <ErrorMessage message={error} onRetry={refetch} />;

  const results = data.results.map((r) => ({ ...r, label: `${r.method} (${r.setting})` }));
  const summary = data.nonIid?.repeatability?.summary ?? {};
  const seeds = new Set((data.nonIid?.repeatability?.runs ?? []).map((r) => r.Seed));

  return (
    <div>
      <PageHeader
        title="Experiments"
        subtitle="Centralised MLP, FedAvg, and quality-aware aggregation"
        badge={data.mock ? 'Mock data (development)' : 'Flower controlled runs'}
      />

      <ControlledSummaryCard />

      <Card title="Performance Comparison" subtitle={`${EARLIER_LABEL} — grouped metrics by method and setting (artifacts/)`} className="mb-8">
        <ExperimentComparisonChart data={results} />
      </Card>

      <Card title="Detailed Results" subtitle={`${EARLIER_LABEL} — Unavailable = not recorded in the saved artifacts`} className="mb-8">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-surface-border text-left text-xs text-gray-500">
                <th className="pb-3 pr-4 font-medium">Method</th>
                <th className="pb-3 pr-4 font-medium">Setting</th>
                {METRICS.map((m) => (
                  <th key={m.key} className="pb-3 pr-4 font-medium">{m.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {results.map((row) => (
                <tr key={row.label} className="border-b border-surface-border/50">
                  <td className="py-3 pr-4 font-medium text-white">{row.method}</td>
                  <td className="py-3 pr-4 text-gray-400">{row.setting}</td>
                  {METRICS.map((m) => (
                    <td key={m.key} className="py-3 pr-4 font-mono text-gray-300">
                      {m.percent ? pct(row[m.key]) : text(row[m.key])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {Object.keys(summary).length > 0 && (
        <Card
          title="Non-IID Repeatability"
          subtitle={`${EARLIER_LABEL} — mean ± std (percentage points) across ${seeds.size} seeds`}
        >
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-surface-border text-left text-xs text-gray-500">
                  <th className="pb-3 pr-4 font-medium">Method</th>
                  {SUMMARY_METRICS.map((m) => (
                    <th key={m.key} className="pb-3 pr-4 font-medium">{m.label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.entries(summary).map(([method, stats]) => (
                  <tr key={method} className="border-b border-surface-border/50">
                    <td className="py-3 pr-4 font-medium text-white">{method}</td>
                    {SUMMARY_METRICS.map((m) => (
                      <td key={m.key} className="py-3 pr-4 font-mono text-gray-300">{meanStd(stats[m.key])}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <LiveSimulationCard />
      <FlowerRunsCard />
    </div>
  );
}
