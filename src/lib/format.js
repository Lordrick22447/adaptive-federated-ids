export const pct = (v, digits = 1) => `${(v * 100).toFixed(digits)}%`;
export const share = (part, whole, digits = 1) => (whole ? pct(part / whole, digits) : 'none yet');
export const count = (v) => Math.round(v).toLocaleString('en-US');

export function bytes(n) {
  if (n < 1000) return `${n} B`;
  if (n < 1e6) return `${(n / 1000).toFixed(1)} KB`;
  return `${(n / 1e6).toFixed(1)} MB`;
}

export function duration(ms) {
  if (ms < 1) return '<1 ms';
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(1)} s`;
}

/** Feature values range from 0 to billions, so keep them short but readable. */
export function reading(v) {
  const a = Math.abs(v);
  if (a >= 1e6) return `${(v / 1e6).toFixed(1)}M`;
  if (a >= 1e4) return `${(v / 1e3).toFixed(1)}K`;
  return Number.isInteger(v) ? String(v) : v.toFixed(a < 10 ? 2 : 1);
}
