/**
 * API service layer.
 *
 * Default: real mode — calls the FastAPI artifact backend (backend/main.py) via /api.
 * Mock mode is a development-only option: set VITE_USE_MOCK=true (e.g. in .env.local).
 * Mock responses are adapted to the backend's response shape and flagged `mock: true`.
 */

import * as mock from '../data/mockData.js';

const API_BASE = '/api';
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true';

const delay = (ms = 300) => new Promise((resolve) => setTimeout(resolve, ms));

async function fetchJson(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: { 'Content-Type': 'application/json', ...options.headers },
      ...options,
    });
  } catch {
    throw new Error('Backend unreachable. Start the FastAPI server on port 8000 (see backend/README.md).');
  }
  if (!response.ok) {
    let detail = '';
    try {
      const body = await response.json();
      detail = typeof body.detail === 'string' ? body.detail : '';
    } catch {
      // non-JSON error body
    }
    if (response.status === 503 && !detail) {
      throw new Error('Required artifacts are unavailable on the backend (HTTP 503).');
    }
    throw new Error(`API error: ${response.status} ${detail || response.statusText}`);
  }
  return response.json();
}

const mockEnvelope = (data) => ({
  status: 'mock',
  mock: true,
  flower: 'Integrated (simulation)',
  sources: ['src/data/mockData.js'],
  unavailable: {},
  ...data,
});

const mockClient = (c) => ({
  id: c.id,
  name: c.name,
  status: null,
  dataProfile: c.dataProfile,
  localSamples: c.localSamples,
  qualityAwareWeight: null,
  fedavgWeight: null,
});

/** GET /api/dashboard */
export async function getDashboardStats() {
  if (!USE_MOCK) return fetchJson('/dashboard');
  await delay();
  return mockEnvelope({
    simulatedClients: mock.clients.length,
    connectedClients: null,
    communicationRound: null,
    detectedAttacks: null,
    globalModel: 'Mock fixture',
    globalAccuracy: mock.dashboardStats.globalAccuracy,
    globalF1: mock.dashboardStats.globalF1,
    globalMacroF1: null,
    performanceOverRoundsMethod: 'Mock fixture',
    performanceOverRounds: mock.performanceOverRounds,
  });
}

/** GET /api/clients */
export async function getClients() {
  if (!USE_MOCK) return fetchJson('/clients');
  await delay();
  return mockEnvelope({ clients: mock.clients.map(mockClient) });
}

/** GET /api/clients/:id */
export async function getClientDetails(clientId) {
  if (!USE_MOCK) return fetchJson(`/clients/${encodeURIComponent(clientId)}`);
  await delay();
  const d = mock.clientDetailsMap[clientId];
  if (!d) throw new Error(`Client not found: ${clientId}`);
  return mockEnvelope({
    ...d,
    localValidationMacroF1: null,
    localValidationLoss: null,
    fedavgWeight: null,
    qualityAwareWeight: null,
  });
}

/** GET /api/model */
export async function getGlobalModelStats() {
  if (!USE_MOCK) return fetchJson('/model');
  await delay();
  const m = mock.globalModelStats;
  return mockEnvelope({
    globalModel: 'Mock fixture',
    architecture: m.architecture,
    featureCount: null,
    classCount: null,
    accuracy: m.accuracy,
    precision: m.precision,
    recall: m.recall,
    f1: m.f1,
    macroF1: null,
    rocAuc: null,
    convergenceMethod: 'Mock fixture',
    convergence: m.convergence,
    comparison: m.comparison.map((c) => ({ ...c, macroF1: null })),
  });
}

/** GET /api/dataset */
export async function getDatasetStats() {
  if (!USE_MOCK) return fetchJson('/dataset');
  await delay();
  const d = mock.datasetStats;
  return mockEnvelope({
    name: d.name,
    featureCount: d.featureCount,
    numClasses: d.numClasses,
    csvSources: d.csvSources,
    classDistributionSource: 'Mock fixture',
    partitionRecords: d.totalRecords,
    benignRecords: d.benignRecords,
    attackRecords: d.attackRecords,
    mostFrequentAttack: d.mostFrequentAttack,
    leastFrequentAttack: d.leastFrequentAttack,
    classDistribution: d.classDistribution,
  });
}

/** GET /api/experiments */
export async function getExperimentResults() {
  if (!USE_MOCK) return fetchJson('/experiments');
  await delay();
  return mockEnvelope({
    results: mock.experimentResults.map((r) => ({ ...r, setting: 'mock', macroF1: null })),
    nonIid: { rounds: [], perClass: [], repeatability: { runs: [], summary: {}, pairedMacroF1: [] } },
  });
}

/** GET /api/flower-runs — saved Flower simulation runs from f1/runs (read-only) */
export async function getFlowerRuns() {
  if (!USE_MOCK) return fetchJson('/flower-runs');
  await delay();
  return mockEnvelope({ count: 0, runs: [], note: 'No Flower runs in mock mode.' });
}

/** GET /api/controlled-summary — Flower controlled runs and the matched centralised baseline */
export async function getControlledSummary() {
  if (USE_MOCK) throw new Error('Controlled-run results are unavailable in mock mode.');
  return fetchJson('/controlled-summary');
}

const MOCK_LIVE_ERROR = 'Live Flower simulation is unavailable in mock mode.';

/** GET /api/flower-live — fixed settings and the most recent live run (or null) */
export async function getLiveSimulation() {
  if (USE_MOCK) throw new Error(MOCK_LIVE_ERROR);
  return fetchJson('/flower-live');
}

/** POST /api/flower-live/start — launch a short real Flower simulation */
export async function startLiveSimulation(strategy) {
  if (USE_MOCK) throw new Error(MOCK_LIVE_ERROR);
  return fetchJson('/flower-live/start', { method: 'POST', body: JSON.stringify({ strategy }) });
}

/** GET /api/flower-live/:runId — process state, completed rounds and real per-round metrics */
export async function getLiveSimulationRun(runId) {
  if (USE_MOCK) throw new Error(MOCK_LIVE_ERROR);
  return fetchJson(`/flower-live/${encodeURIComponent(runId)}`);
}

const MOCK_INFERENCE_ERROR = 'Inference is unavailable in mock mode. No result is fabricated.';

/** GET /api/models — saved model checkpoints available for inference */
export async function getModels() {
  if (USE_MOCK) throw new Error(MOCK_INFERENCE_ERROR);
  return fetchJson('/models');
}

/** GET /api/samples — index and dataset label of each demo row */
export async function getSamples() {
  if (USE_MOCK) throw new Error(MOCK_INFERENCE_ERROR);
  return fetchJson('/samples');
}

/** GET /api/samples/:index — the 70 features (in training order) and label of one demo row */
export async function getSample(index) {
  if (USE_MOCK) throw new Error(MOCK_INFERENCE_ERROR);
  return fetchJson(`/samples/${encodeURIComponent(index)}`);
}

/**
 * POST /api/predict — real inference with the saved MLP.
 * Never fabricates a result: any failure is surfaced to the caller.
 */
export async function predictTraffic(features, { model, sampleIndex } = {}) {
  if (USE_MOCK) throw new Error(MOCK_INFERENCE_ERROR);
  let response;
  try {
    response = await fetch(`${API_BASE}/predict`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ features, model, sample_index: sampleIndex ?? null }),
    });
  } catch {
    throw new Error('Backend unreachable. Prediction is unavailable.');
  }
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      if (typeof body.detail === 'string') detail = body.detail;
      else if (body.detail?.errors) detail = `${body.detail.message}: ${body.detail.errors.join('; ')}`;
      else if (Array.isArray(body.detail)) detail = body.detail.map((d) => d.msg).join('; ');
    } catch {
      // non-JSON error body
    }
    throw new Error(`Prediction failed (${response.status}): ${detail}`);
  }
  return response.json();
}
