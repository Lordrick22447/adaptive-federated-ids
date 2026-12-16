import { NA, pct } from '../utils/format';

export const EARLIER_LABEL = 'Earlier experiment, different test set';

const METHODS = [
  { key: 'fedavg', label: 'FedAvg' },
  { key: 'quality_aware', label: 'Quality-aware' },
  { key: 'centralised', label: 'Centralised baseline' },
];

/** "96.5% ± 0.15" — mean as a percentage, std in percentage points. */
export function meanStd(ms) {
  if (!ms || typeof ms.mean !== 'number') return NA;
  return typeof ms.std === 'number' ? `${pct(ms.mean)} ± ${(ms.std * 100).toFixed(2)}` : pct(ms.mean);
}

export function methodResults(summary) {
  return METHODS.map((m) => ({
    ...m,
    result: m.key === 'centralised' ? summary.centralised : summary.strategies?.[m.key],
  }));
}

/** One-line description of the controlled setup, from the runs' own config. */
export function setupText(summary) {
  const c = summary.config ?? {};
  const fraction = typeof c['train-fraction'] === 'number' ? `${(c['train-fraction'] * 100).toFixed(0)}% of each client's partition` : 'subset';
  return `${c['num-clients']} clients, ${c.rounds} rounds × ${c['local-epochs']} local epoch, ${fraction}, `
    + `${summary.testRows?.toLocaleString() ?? NA} test rows (F1 over ${summary.f1LabelCount ?? NA} classes present), `
    + `seeds ${summary.seeds?.join(', ')}`;
}

export default function ControlledSummaryTable({ summary }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-surface-border text-left text-xs text-gray-500">
            <th className="pb-3 pr-4 font-medium">Method</th>
            <th className="pb-3 pr-4 font-medium">Seeds</th>
            <th className="pb-3 pr-4 font-medium">Accuracy</th>
            <th className="pb-3 pr-4 font-medium">Macro F1</th>
            <th className="pb-3 pr-4 font-medium">Weighted F1</th>
            <th className="pb-3 pr-4 font-medium">Macro F1 per seed</th>
          </tr>
        </thead>
        <tbody>
          {methodResults(summary).map(({ key, label, result }) => (
            <tr key={key} className="border-b border-surface-border/50">
              <td className="py-3 pr-4 font-medium text-white">{label}</td>
              {result ? (
                <>
                  <td className="py-3 pr-4 font-mono text-gray-300">{result.n}</td>
                  <td className="py-3 pr-4 font-mono text-gray-300">{meanStd(result.accuracy)}</td>
                  <td className="py-3 pr-4 font-mono text-gray-300">{meanStd(result.macroF1)}</td>
                  <td className="py-3 pr-4 font-mono text-gray-300">{meanStd(result.weightedF1)}</td>
                  <td className="py-3 pr-4 font-mono text-xs text-gray-400">
                    {result.runs.map((r) => `s${r.seed}: ${pct(r.macroF1)}`).join('  ')}
                  </td>
                </>
              ) : (
                <td colSpan={5} className="py-3 pr-4 text-gray-500">No matching saved runs</td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-3 text-xs text-gray-500">Mean ± sample standard deviation (percentage points) across seeds.</p>
    </div>
  );
}
