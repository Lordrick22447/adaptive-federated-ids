import { useCallback, useEffect, useRef, useState } from 'react';
import { getFlows } from '../lib/api';
import { outcome } from '../lib/attacks';

const KEEP = 80;
const EMPTY = { checked: 0, caught: 0, missed: 0, 'false-alarm': 0, normal: 0 };

/**
 * Replays recorded flows one at a time. The verdicts are the model's own; only the timing is ours.
 * `onEnter` is called as each flow sets off; its verdict is counted `delay` ms later.
 */
export function useTraffic({ interval = 450, paused = false, delay = 0, onEnter, onVerdict } = {}) {
  const [flows, setFlows] = useState([]);
  const [totals, setTotals] = useState(EMPTY);
  const [error, setError] = useState(null);
  const queue = useRef([]);
  const urgent = useRef([]);
  const cursor = useRef(Math.floor(Math.random() * 40000));
  const attackCursor = useRef({});
  const loading = useRef(false);
  const seq = useRef(0);
  const handlers = useRef({});
  handlers.current = { onEnter, onVerdict };
  const timers = useRef(new Set());
  useEffect(() => {
    const pending = timers.current;
    return () => pending.forEach(clearTimeout);
  }, []);

  const refill = useCallback(async () => {
    if (loading.current || queue.current.length > 15) return;
    loading.current = true;
    try {
      const d = await getFlows({ start: cursor.current, count: 60 });
      cursor.current = d.next;
      queue.current.push(...d.flows);
      setError(null);
    } catch (e) {
      setError(e.message);
    } finally {
      loading.current = false;
    }
  }, []);

  useEffect(() => {
    if (paused) return undefined;
    refill();
    const ticker = setInterval(() => {
      if (document.hidden) return;
      const next = urgent.current.shift() ?? queue.current.shift();
      refill();
      if (!next) return;
      const flow = { ...next, key: (seq.current += 1), outcome: outcome(next) };
      handlers.current.onEnter?.(flow);
      const timer = setTimeout(() => {
        timers.current.delete(timer);
        setFlows((list) => [flow, ...list].slice(0, KEEP));
        setTotals((t) => ({ ...t, checked: t.checked + 1, [flow.outcome]: t[flow.outcome] + 1 }));
        handlers.current.onVerdict?.(flow);
      }, delay);
      timers.current.add(timer);
    }, interval);
    return () => clearInterval(ticker);
  }, [interval, paused, delay, refill]);

  /** Put real recorded flows of one attack at the front of the line. */
  const send = useCallback(async (attack, amount = 10) => {
    const start = attackCursor.current[attack] ?? 0;
    const d = await getFlows({ attack, start, count: amount });
    attackCursor.current[attack] = d.next;
    urgent.current.push(...d.flows.map((f, i) => ({ ...f, sent: attack, first: i === 0 })));
  }, []);

  return { flows, totals, error, send };
}
