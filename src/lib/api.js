/** Calls to the FastAPI backend (backend/main.py). Every failure is shown; nothing is made up. */

async function request(path, options) {
  let response;
  try {
    response = await fetch(`/api${path}`, options);
  } catch {
    throw new Error('The backend is not running. Start it on port 8000, then try again.');
  }
  if (!response.ok) {
    let detail = '';
    try {
      const body = await response.json();
      if (typeof body.detail === 'string') detail = body.detail;
    } catch {
      // not JSON: Vite's proxy answers 500 with no body when the backend is down
    }
    throw new Error(detail || (response.status >= 500
      ? 'The backend is not responding. Check that it is running on port 8000.'
      : `Request failed (${response.status}).`));
  }
  return response;
}

const json = async (path, options) => (await request(path, options)).json();

export const getDetector = () => json('/detector');
export const getFlows = (params) => json(`/detector/flows?${new URLSearchParams(params)}`);
export const getFlow = (id) => json(`/detector/flows/${id}`);
export const getServers = () => json('/log-check');
export const checkLog = (text) =>
  json('/log-check', { method: 'POST', headers: { 'Content-Type': 'text/csv' }, body: text });
export const getSampleLog = async () => (await request('/log-check/sample')).text();
export const getTrainingReplay = () => json('/training-replay');
export const getFindings = () => json('/findings');
export const getLiveTraining = () => json('/flower-live');
export const getLiveTrainingRun = (id) => json(`/flower-live/${encodeURIComponent(id)}`);
export const startLiveTraining = (strategy) =>
  json('/flower-live/start', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ strategy }),
  });
