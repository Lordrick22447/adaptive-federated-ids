import { useState } from 'react';
import { Search, ShieldCheck, ShieldAlert, AlertTriangle, Download } from 'lucide-react';
import { predictTraffic, getSamples, getSample, getModels } from '../services/api';
import { useApi } from '../hooks/useApi';
import { Card, PageHeader, Badge, LoadingSpinner } from '../components/ui';
import { pct, text } from '../utils/format';

const inputClass =
  'w-full rounded border border-surface-border bg-surface-raised px-3 py-2 font-mono text-sm text-white outline-none transition-colors focus:border-accent/50';

// Send numbers where the field parses; otherwise send the raw text so the backend reports it.
const toPayload = (values) =>
  Object.fromEntries(
    Object.entries(values).map(([k, v]) => {
      const n = Number(v);
      return [k, v !== '' && Number.isFinite(n) ? n : v];
    })
  );

export default function IntrusionDetection() {
  const { data: samples, error: samplesError } = useApi(getSamples);
  const { data: models } = useApi(getModels);

  const [sampleIndex, setSampleIndex] = useState('0');
  const [sample, setSample] = useState(null); // { index, label, features }
  const [values, setValues] = useState(null); // feature name -> input text
  const [model, setModel] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [loadingSample, setLoadingSample] = useState(false);
  const [error, setError] = useState(null);

  const handleLoadSample = async () => {
    setLoadingSample(true);
    setError(null);
    setResult(null);
    try {
      const s = await getSample(sampleIndex);
      setSample(s);
      setValues(Object.fromEntries(Object.entries(s.features).map(([k, v]) => [k, String(v)])));
    } catch (err) {
      setError(err.message || 'Failed to load sample');
    } finally {
      setLoadingSample(false);
    }
  };

  const handleChange = (key, value) => {
    setValues((prev) => ({ ...prev, [key]: value }));
  };

  const handleAnalyze = async () => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const response = await predictTraffic(toPayload(values), {
        model: model || undefined,
        sampleIndex: sample?.index,
      });
      setResult(response);
    } catch (err) {
      setError(err.message || 'Prediction failed');
    } finally {
      setLoading(false);
    }
  };

  const isAttack = result && result.prediction !== 'BENIGN';
  const availableModels = models?.models?.filter((m) => m.available) ?? [];

  return (
    <div>
      <PageHeader
        title="Intrusion Detection"
        subtitle="Classify a network flow with the saved global federated model"
        badge="Real inference (saved MLP)"
      />

      <div className="mb-6 flex items-start gap-3 rounded-lg border border-accent-amber/30 bg-accent-amber/5 px-4 py-3">
        <AlertTriangle size={18} className="mt-0.5 flex-shrink-0 text-accent-amber" />
        <p className="text-sm text-gray-300">
          {samples?.note ??
            'Demonstration rows from the cleaned dataset; not a verified independent test set.'}{' '}
          Results here illustrate inference only and are not a measure of test accuracy.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Network Flow Features" subtitle="Load a demo row (70 features, training order), optionally edit, then analyze">
          <div className="mb-4 grid gap-3 sm:grid-cols-[1fr_auto]">
            <div>
              <label className="mb-1.5 block text-xs text-gray-500">
                Demo sample {samples ? `(${samples.count} rows from ${samples.source})` : ''}
              </label>
              <select
                value={sampleIndex}
                onChange={(e) => setSampleIndex(e.target.value)}
                disabled={!samples}
                className={inputClass}
              >
                {(samples?.samples ?? []).map((s) => (
                  <option key={s.index} value={s.index}>
                    #{s.index} — dataset label: {text(s.label)}
                  </option>
                ))}
              </select>
            </div>
            <button
              onClick={handleLoadSample}
              disabled={!samples || loadingSample}
              className="flex items-center justify-center gap-2 self-end rounded-lg border border-accent/40 px-4 py-2 text-sm text-accent transition-colors hover:bg-accent/10 disabled:opacity-50"
            >
              <Download size={16} />
              {loadingSample ? 'Loading...' : 'Load sample'}
            </button>
          </div>

          <div className="mb-4">
            <label className="mb-1.5 block text-xs text-gray-500">Model</label>
            <select value={model} onChange={(e) => setModel(e.target.value)} disabled={!models} className={inputClass}>
              {availableModels.map((m) => (
                <option key={m.key} value={m.key === models.default ? '' : m.key}>
                  {m.method} ({m.setting}){m.key === models.default ? ' — default' : ''}
                </option>
              ))}
            </select>
          </div>

          {samplesError && <p className="mb-4 text-sm text-accent-red">{samplesError}</p>}

          {values ? (
            <div className="grid max-h-96 gap-3 overflow-y-auto pr-1 sm:grid-cols-2">
              {Object.keys(values).map((key) => (
                <div key={key}>
                  <label className="mb-1 block truncate text-xs text-gray-500" title={key}>{key}</label>
                  <input
                    type="text"
                    inputMode="decimal"
                    value={values[key]}
                    onChange={(e) => handleChange(key, e.target.value)}
                    className={inputClass}
                  />
                </div>
              ))}
            </div>
          ) : (
            <p className="py-6 text-center text-sm text-gray-500">Load a sample to populate the 70 model features.</p>
          )}

          <button
            onClick={handleAnalyze}
            disabled={loading || !values}
            className="mt-6 flex w-full items-center justify-center gap-2 rounded-lg bg-accent px-4 py-3 text-sm font-medium text-white transition-colors hover:bg-accent-muted disabled:opacity-50"
          >
            {loading ? (
              <>
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                Analyzing...
              </>
            ) : (
              <>
                <Search size={16} />
                Analyze Traffic
              </>
            )}
          </button>
        </Card>

        <div className="space-y-6">
          <Card title="Prediction Result">
            {!result && !loading && !error && (
              <div className="flex flex-col items-center justify-center py-12 text-center">
                <ShieldCheck size={48} className="mb-4 text-gray-600" />
                <p className="text-sm text-gray-500">
                  Load a sample and click &quot;Analyze Traffic&quot; to classify the network flow.
                </p>
                <p className="mt-2 text-xs text-gray-600">
                  Calls POST /api/predict. Any failure is shown as an error; no fallback result is generated.
                </p>
              </div>
            )}

            {loading && (
              <div className="py-12">
                <LoadingSpinner message="Running prediction..." />
              </div>
            )}

            {error && (
              <div className="flex items-start gap-3 rounded border border-accent-red/30 bg-accent-red/10 p-4">
                <AlertTriangle className="flex-shrink-0 text-accent-red" size={20} />
                <p className="break-words text-sm text-accent-red">{error}</p>
              </div>
            )}

            {result && !loading && (
              <div className="space-y-6">
                <div
                  className={`flex flex-col items-center rounded-lg border p-8 ${
                    isAttack
                      ? 'border-accent-red/30 bg-accent-red/5'
                      : 'border-accent-green/30 bg-accent-green/5'
                  }`}
                >
                  {isAttack ? (
                    <ShieldAlert size={48} className="mb-4 text-accent-red" />
                  ) : (
                    <ShieldCheck size={48} className="mb-4 text-accent-green" />
                  )}
                  <p className={`text-2xl font-bold ${isAttack ? 'text-accent-red' : 'text-accent-green'}`}>
                    {isAttack ? 'ATTACK DETECTED' : 'BENIGN'}
                  </p>
                  {isAttack && (
                    <p className="mt-2 text-sm text-gray-400">
                      Predicted class: <Badge variant="attack">{result.prediction}</Badge>
                    </p>
                  )}
                  <p className="mt-4 font-mono text-sm text-gray-400">
                    Confidence (softmax): <span className="text-white">{pct(result.confidence)}</span>
                  </p>
                </div>

                <dl className="space-y-2 text-xs">
                  {(result.top_predictions ?? []).map((p) => (
                    <div key={p.label} className="flex justify-between">
                      <dt className="text-gray-500">{p.label}</dt>
                      <dd className="font-mono text-gray-300">{pct(p.probability, 2)}</dd>
                    </div>
                  ))}
                </dl>

                <div className="rounded border border-surface-border bg-surface-raised p-3 text-xs">
                  <p className="text-gray-500">
                    Dataset label{result.sample_index != null ? ` (sample #${result.sample_index})` : ''}:{' '}
                    <span className="font-medium text-white">{text(result.actual_label)}</span>
                  </p>
                  {result.sample_note && <p className="mt-1 text-gray-600">{result.sample_note}</p>}
                </div>
              </div>
            )}
          </Card>

          <Card title="Model Provenance">
            {result?.model ? (
              <dl className="space-y-2 text-sm">
                <div className="flex justify-between gap-4">
                  <dt className="text-gray-500">Method</dt>
                  <dd className="text-gray-300">{result.model.method} ({result.model.setting})</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-gray-500">Checkpoint</dt>
                  <dd className="truncate font-mono text-xs text-gray-300">{result.model.file}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-gray-500">Architecture</dt>
                  <dd className="font-mono text-xs text-gray-300">{result.model.architecture}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-gray-500">Preprocessing</dt>
                  <dd className="font-mono text-xs text-gray-300">{result.model.scaler}</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="text-gray-500">SHA-256</dt>
                  <dd className="truncate font-mono text-xs text-gray-400" title={result.model.sha256}>
                    {result.model.sha256.slice(0, 16)}…
                  </dd>
                </div>
                {result.model.run && (
                  <p className="rounded border border-accent-amber/30 bg-accent-amber/5 p-2 text-xs text-gray-400">
                    {result.model.run.folder} ({text(result.model.run.rounds)} rounds). {result.model.run.note}
                  </p>
                )}
              </dl>
            ) : (
              <p className="text-sm text-gray-500">Shown after a prediction. Inference uses saved weights; nothing is retrained.</p>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
