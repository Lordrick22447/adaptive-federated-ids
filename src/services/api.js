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
    if (response.status === 503) {
      throw new Error('Required artifacts are unavailable on the backend (HTTP 503).');
    }
    throw new Error(`API error: ${response.status} ${detail || response.statusText}`);
  }
  return response.json();
}

const mockEnvelope = (data) => ({
  status: 'mock',
  mock: true,
  flower: 'not integrated',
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

/**
 * POST /api/predict — not implemented on the backend yet.
 * Never fabricates a result: any failure is surfaced to the caller.
 */
export async function predictTraffic(features) {
  if (USE_MOCK) {
    throw new Error('Prediction is unavailable in mock mode. No result is fabricated.');
  }
  let response;
  try {
    response = await fetch(`${API_BASE}/predict`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(features),
    });
  } catch {
    throw new Error('Backend unreachable. Prediction is unavailable.');
  }
  if ([404, 405, 501].includes(response.status)) {
    throw new Error('Prediction unavailable: POST /api/predict is not implemented on the backend yet.');
  }
  if (!response.ok) {
    throw new Error(`Prediction failed: ${response.status} ${response.statusText}`);
  }
  return response.json();
}

export const defaultTrafficFeatures = mock.defaultTrafficFeatures;
