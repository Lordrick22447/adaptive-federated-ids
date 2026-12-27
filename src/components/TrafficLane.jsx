import { forwardRef, useEffect, useImperativeHandle, useRef } from 'react';

const COLOURS = { normal: '#85858f', caught: '#ff5a1f', flagged: '#ff5a1f', 'false-alarm': '#ffb02e', missed: '#ffb02e' };
const TRAVEL_MS = 2600;
const GATE = 0.46; // detector position across the lane
/** Time from entering the lane to reaching the detector. */
export const GATE_MS = TRAVEL_MS * GATE;

/** Each dot is one real flow. It crosses the detector, then flagged flows are pulled into the alert lane. */
const TrafficLane = forwardRef(function TrafficLane({ paused }, ref) {
  const canvas = useRef(null);
  const dots = useRef([]);
  const pausedRef = useRef(paused);
  pausedRef.current = paused;

  useImperativeHandle(ref, () => ({
    push: (flow) => {
      if (dots.current.length < 150) dots.current.push({ outcome: flow.outcome, age: 0, lane: Math.random() });
    },
  }), []);

  useEffect(() => {
    const el = canvas.current;
    const ctx = el.getContext('2d');
    let frame;
    let last = performance.now();
    const draw = (now) => {
      const dt = Math.min(now - last, 1000);
      last = now;
      const w = el.clientWidth;
      const h = el.clientHeight;
      const dpr = window.devicePixelRatio || 1;
      if (el.width !== Math.round(w * dpr) || el.height !== Math.round(h * dpr)) {
        el.width = Math.round(w * dpr);
        el.height = Math.round(h * dpr);
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      const gate = w * GATE;
      const alertY = h * 0.2;
      const beam = ctx.createLinearGradient(0, 0, 0, h);
      beam.addColorStop(0, 'rgba(255,59,48,0)');
      beam.addColorStop(0.5, 'rgba(255,120,40,0.9)');
      beam.addColorStop(1, 'rgba(255,159,26,0)');
      ctx.fillStyle = beam;
      ctx.fillRect(gate - 1, 0, 2, h);
      dots.current = dots.current.filter((d) => {
        if (!pausedRef.current) d.age += dt;
        const p = d.age / TRAVEL_MS;
        if (p > 1) return false;
        const x = p * w;
        const base = h * (0.42 + d.lane * 0.46);
        const past = x > gate;
        const flagged = d.outcome !== 'normal' && d.outcome !== 'missed';
        const lift = flagged && past ? Math.min(1, (x - gate) / (w * 0.16)) : 0;
        const ease = lift * lift * (3 - 2 * lift);
        const y = base + (alertY + (d.lane - 0.5) * h * 0.16 - base) * ease;
        ctx.beginPath();
        ctx.arc(x, y, past && d.outcome !== 'normal' ? 5.5 : 3.5, 0, Math.PI * 2);
        if (past && (d.outcome === 'false-alarm' || d.outcome === 'missed')) {
          ctx.strokeStyle = COLOURS[d.outcome];
          ctx.lineWidth = 2;
          ctx.stroke();
        } else {
          ctx.fillStyle = past ? COLOURS[d.outcome] : '#e6e6ea';
          ctx.fill();
        }
        return true;
      });
      frame = requestAnimationFrame(draw);
    };
    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  }, []);

  return (
    <div className="relative motion-reduce:hidden">
      <canvas ref={canvas} className="block h-44 w-full sm:h-52" role="img" aria-label="Animation of connections passing through the detector. Flagged ones rise into the alert lane." />
      <span className="absolute left-4 top-3 text-sm text-dim">Incoming</span>
      <span className="absolute left-[46%] top-3 -translate-x-1/2 bg-panel px-2 text-sm font-semibold">Detector</span>
      <span className="absolute right-4 top-3 text-sm text-dim">Alerts</span>
      <span className="absolute bottom-3 right-4 text-sm text-dim">Allowed through</span>
    </div>
  );
});

export default TrafficLane;
