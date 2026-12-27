import { useReducedMotion } from '../hooks/useMedia';

// Five sites sit on the horizon; pulses carry their model updates to one shared point.
const C = { x: 930, y: 1240, r: 830 };
const HUB = { x: 1010, y: 150 };
const NODES = [-128, -112, -94, -76, -60].map((deg) => {
  const a = (deg * Math.PI) / 180;
  return { x: C.x + C.r * Math.cos(a), y: C.y + C.r * Math.sin(a) };
});
// Nearly straight, so the left-hand lines clear both the headline and the horizon.
const path = (n) => `M${n.x},${n.y} Q${n.x + (HUB.x - n.x) * 0.45},${n.y - (n.y - HUB.y) * 0.54} ${HUB.x},${HUB.y}`;

export default function Horizon({ className }) {
  const still = useReducedMotion();
  return (
    <svg className={className} viewBox="0 0 1440 760" preserveAspectRatio="xMaxYMid slice" aria-hidden="true">
      <defs>
        <radialGradient id="planet" cx={C.x} cy={C.y} r={C.r} gradientUnits="userSpaceOnUse">
          <stop offset="0.62" stopColor="#050506" />
          <stop offset="0.86" stopColor="#3a0a08" />
          <stop offset="0.96" stopColor="#a51d12" />
          <stop offset="1" stopColor="#ff6a1f" />
        </radialGradient>
        <linearGradient id="rim" x1="0" x2="1">
          <stop stopColor="#d7192a" stopOpacity="0" />
          <stop offset="0.35" stopColor="#ff4a26" />
          <stop offset="0.6" stopColor="#fff1dc" />
          <stop offset="1" stopColor="#ff9f1a" />
        </linearGradient>
        <radialGradient id="hub"><stop stopColor="#ff5a1f" stopOpacity="0.65" /><stop offset="1" stopColor="#ff5a1f" stopOpacity="0" /></radialGradient>
        <filter id="glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="26" /></filter>
      </defs>
      <circle cx={C.x} cy={C.y} r={C.r} fill="none" stroke="#ff4a1f" strokeWidth="46" opacity="0.55" filter="url(#glow)" />
      <circle cx={C.x} cy={C.y} r={C.r} fill="url(#planet)" />
      <circle cx={C.x} cy={C.y} r={C.r} fill="none" stroke="url(#rim)" strokeWidth="4" />
      {NODES.map((n, i) => (
        <g key={i}>
          <path d={path(n)} fill="none" stroke="#ffffff" strokeOpacity="0.22" strokeWidth="1.5" />
          {!still && (
            <circle r="5" fill="#fff">
              <animateMotion dur="3.2s" begin={`${i * 0.45}s`} repeatCount="indefinite" path={path(n)} />
              <animate attributeName="opacity" values="0;1;1;0" dur="3.2s" begin={`${i * 0.45}s`} repeatCount="indefinite" />
            </circle>
          )}
          <circle cx={n.x} cy={n.y} r="9" fill="#050506" stroke="#fff" strokeWidth="3" />
        </g>
      ))}
      <circle cx={HUB.x} cy={HUB.y} r="90" fill="url(#hub)" />
      <circle cx={HUB.x} cy={HUB.y} r="13" fill="#ff5a1f" stroke="#fff" strokeWidth="3" />
    </svg>
  );
}
