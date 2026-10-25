/**
 * API service layer — swap mock implementations for fetch() when backend is ready.
 */

import {
  dashboardStats,
  performanceOverRounds,
  clients,
  clientDetailsMap,
  globalModelStats,
  datasetStats,
  experimentResults,
  defaultTrafficFeatures,
} from '../data/mockData.js';

const API_BASE = '/api';
const USE_MOCK = true; // Set to false when Python backend is available

const delay = (ms = 300) => new Promise((resolve) => setTimeout(resolve, ms));

async function fetchJson(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });
  if (!response.ok) {
    throw new Error(`API error: ${response.status} ${response.statusText}`);
  }
  return response.json();
}

/**
 * GET /api/dashboard
 * @returns {Promise<import('../types').DashboardStats & { performanceOverRounds: import('../types').PerformanceRound[] }>}
 */
export async function getDashboardStats() {
  if (USE_MOCK) {
    await delay();
    return { ...dashboardStats, performanceOverRounds };
  }
  return fetchJson('/dashboard');
}

/**
 * GET /api/clients
 * @returns {Promise<import('../types').Client[]>}
 */
export async function getClients() {
  if (USE_MOCK) {
    await delay();
    return clients;
  }
  return fetchJson('/clients');
}

/**
 * GET /api/clients/:id
 * @param {string} clientId
 * @returns {Promise<import('../types').ClientDetails>}
 */
export async function getClientDetails(clientId) {
  if (USE_MOCK) {
    await delay();
    const details = clientDetailsMap[clientId];
    if (!details) throw new Error(`Client not found: ${clientId}`);
    return details;
  }
  return fetchJson(`/clients/${clientId}`);
}

/**
 * GET /api/model
 * @returns {Promise<import('../types').GlobalModelStats>}
 */
export async function getGlobalModelStats() {
  if (USE_MOCK) {
    await delay();
    return globalModelStats;
  }
  return fetchJson('/model');
}

/**
 * GET /api/dataset
 * @returns {Promise<import('../types').DatasetStats>}
 */
export async function getDatasetStats() {
  if (USE_MOCK) {
    await delay();
    return datasetStats;
  }
  return fetchJson('/dataset');
}

/**
 * GET /api/experiments
 * @returns {Promise<import('../types').ExperimentResult[]>}
 */
export async function getExperimentResults() {
  if (USE_MOCK) {
    await delay();
    return experimentResults;
  }
  return fetchJson('/experiments');
}

/**
 * POST /api/predict
 * @param {import('../types').TrafficFeatures} features
 * @returns {Promise<import('../types').PredictResponse>}
 */
export async function predictTraffic(features) {
  try {
    const response = await fetch(`${API_BASE}/predict`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(features),
    });

    if (response.ok) {
      const data = await response.json();
      return { ...data, demoMode: false };
    }
  } catch {
    // Backend unavailable — fall through to demo mode
  }

  await delay(600);
  return runDemoPrediction(features);
}

/**
 * Demo-mode prediction when backend is unavailable.
 * Uses simple heuristics — NOT a real ML model.
 * @param {import('../types').TrafficFeatures} features
 * @returns {import('../types').PredictResponse}
 */
function runDemoPrediction(features) {
  const isSuspicious =
    features.flowPacketsPerSec > 100 ||
    features.totalForwardPackets > 500 ||
    features.destinationPort === 22 && features.flowDuration < 5000;

  if (isSuspicious) {
    return {
      prediction: 'ATTACK',
      confidence: 0.78 + Math.random() * 0.15,
      model_version: 'demo-heuristic-v0',
      attackCategory: features.flowPacketsPerSec > 100 ? 'DDoS' : 'SSH-Patator',
      demoMode: true,
    };
  }

  return {
    prediction: 'BENIGN',
    confidence: 0.85 + Math.random() * 0.12,
    model_version: 'demo-heuristic-v0',
    demoMode: true,
  };
}

export { defaultTrafficFeatures };
