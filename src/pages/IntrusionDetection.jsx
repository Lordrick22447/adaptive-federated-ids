import { useState } from 'react';
import { Search, ShieldCheck, ShieldAlert, AlertTriangle } from 'lucide-react';
import { predictTraffic, defaultTrafficFeatures } from '../services/api';
import { Card, PageHeader, Badge, DemoBadge, LoadingSpinner } from '../components/ui';

const featureFields = [
  { key: 'destinationPort', label: 'Destination Port', type: 'number' },
  { key: 'flowDuration', label: 'Flow Duration (µs)', type: 'number' },
  { key: 'totalForwardPackets', label: 'Total Forward Packets', type: 'number' },
  { key: 'totalBackwardPackets', label: 'Total Backward Packets', type: 'number' },
  { key: 'flowBytesPerSec', label: 'Flow Bytes/s', type: 'number', step: '0.1' },
  { key: 'flowPacketsPerSec', label: 'Flow Packets/s', type: 'number', step: '0.01' },
  { key: 'packetLengthMean', label: 'Packet Length Mean', type: 'number', step: '0.1' },
  { key: 'packetLengthStd', label: 'Packet Length Std', type: 'number', step: '0.1' },
  { key: 'forwardPacketLengthMean', label: 'Fwd Packet Length Mean', type: 'number', step: '0.1' },
  { key: 'backwardPacketLengthMean', label: 'Bwd Packet Length Mean', type: 'number', step: '0.1' },
  { key: 'flowIATMean', label: 'Flow IAT Mean', type: 'number', step: '0.1' },
  { key: 'flowIATStd', label: 'Flow IAT Std', type: 'number', step: '0.1' },
];

export default function IntrusionDetection() {
  const [features, setFeatures] = useState(defaultTrafficFeatures);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleChange = (key, value) => {
    setFeatures((prev) => ({ ...prev, [key]: parseFloat(value) || 0 }));
  };

  const handleAnalyze = async () => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const response = await predictTraffic(features);
      setResult(response);
    } catch (err) {
      setError(err.message || 'Prediction failed');
    } finally {
      setLoading(false);
    }
  };

  const isAttack = result?.prediction === 'ATTACK';

  return (
    <div>
      <PageHeader
        title="Intrusion Detection"
        subtitle="Analyze network flow features using the global federated model"
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Network Flow Features" subtitle="Enter flow-level features for classification">
          <div className="grid gap-4 sm:grid-cols-2">
            {featureFields.map(({ key, label, type, step }) => (
              <div key={key}>
                <label className="mb-1.5 block text-xs text-gray-500">{label}</label>
                <input
                  type={type}
                  step={step || '1'}
                  value={features[key]}
                  onChange={(e) => handleChange(key, e.target.value)}
                  className="w-full rounded border border-surface-border bg-surface-raised px-3 py-2 font-mono text-sm text-white outline-none transition-colors focus:border-accent/50"
                />
              </div>
            ))}
          </div>

          <button
            onClick={handleAnalyze}
            disabled={loading}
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
                  Enter flow features and click &quot;Analyze Traffic&quot; to classify the network flow.
                </p>
                <p className="mt-2 text-xs text-gray-600">
                  Will attempt POST /api/predict — falls back to Demo Mode if backend is unavailable.
                </p>
              </div>
            )}

            {loading && (
              <div className="py-12">
                <LoadingSpinner message="Running prediction..." />
              </div>
            )}

            {error && (
              <div className="flex items-center gap-3 rounded border border-accent-red/30 bg-accent-red/10 p-4">
                <AlertTriangle className="text-accent-red" size={20} />
                <p className="text-sm text-accent-red">{error}</p>
              </div>
            )}

            {result && !loading && (
              <div className="space-y-6">
                {result.demoMode && (
                  <div className="rounded border border-accent-cyan/30 bg-accent-cyan/5 px-4 py-3">
                    <div className="flex items-center gap-2">
                      <DemoBadge label="Demo Mode" />
                      <span className="text-xs text-gray-400">
                        Backend unavailable — using heuristic placeholder, not the trained model.
                      </span>
                    </div>
                  </div>
                )}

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
                  {isAttack && result.attackCategory && (
                    <p className="mt-2 text-sm text-gray-400">
                      Category: <Badge variant="attack">{result.attackCategory}</Badge>
                    </p>
                  )}
                  <p className="mt-4 font-mono text-sm text-gray-400">
                    Confidence: <span className="text-white">{(result.confidence * 100).toFixed(1)}%</span>
                  </p>
                  <p className="mt-1 text-xs text-gray-500">
                    Model: {result.model_version}
                  </p>
                </div>
              </div>
            )}
          </Card>

          <Card title="API Integration">
            <div className="space-y-3 font-mono text-xs">
              <div className="rounded bg-surface-raised p-3">
                <p className="text-accent">POST /api/predict</p>
                <pre className="mt-2 overflow-x-auto text-gray-400">
{`{
  "destinationPort": 443,
  "flowDuration": 120000,
  ...
}`}
                </pre>
              </div>
              <div className="rounded bg-surface-raised p-3">
                <p className="text-accent-green">Response</p>
                <pre className="mt-2 overflow-x-auto text-gray-400">
{`{
  "prediction": "BENIGN",
  "confidence": 0.94,
  "model_version": "global-v1"
}`}
                </pre>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
