const isNum = (v) => typeof v === 'number' && Number.isFinite(v);

export const NA = 'Unavailable';

/** Fraction (0–1) as a percentage string, or NA when missing. */
export const pct = (v, digits = 1) => (isNum(v) ? `${(v * 100).toFixed(digits)}%` : NA);

/** Fixed-precision number, or NA when missing. */
export const fixed = (v, digits = 4) => (isNum(v) ? v.toFixed(digits) : NA);

/** Locale-formatted integer, or NA when missing. */
export const count = (v) => (isNum(v) ? v.toLocaleString() : NA);

/** Any value as text, or NA when null/undefined/empty. */
export const text = (v) => (v === null || v === undefined || v === '' ? NA : String(v));
