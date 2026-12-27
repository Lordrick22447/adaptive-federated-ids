import { ChevronLeft, ChevronRight, Pause, Play } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useMedia, useReducedMotion } from '../hooks/useMedia';
import { BENIGN, label } from '../lib/attacks';
import { count, pct } from '../lib/format';

const PHASES = [
  { id: 'train', title: 'Each site trains on its own traffic', ms: 2600 },
  { id: 'send', title: 'Each site sends its model to the server', ms: 2200 },
  { id: 'combine', title: 'The server blends the five models into one', ms: 2200 },
  { id: 'return', title: 'The blended model goes back to every site', ms: 2200 },
];
const RULES = { quality_aware: 'Size × quality', fedavg: 'Size only' };

function phaseText(phase, round, model) {
  const synthetic = round.sites.reduce((n, s) => n + s.synthetic, 0);
  const rows = round.sites.reduce((n, s) => n + s.rows, 0);
  switch (phase) {
    case 'train':
      return `Together they study ${count(rows)} of their own connections, plus ${count(synthetic)} made-up examples of rare attacks (SMOTE) so those are not ignored.`;
    case 'send':
      return `${count(model.parameters)} numbers leave each site, with its row count and a quality score. No traffic does. Bigger dots will count for more.`;
    case 'combine':
      return `Each ring segment is one site's say in the new model. The result scores ${round.macroF1.toFixed(3)} on unseen traffic.`;
    default:
      return 'Every site now holds a model shaped by attacks it may never have seen itself. Then the next round begins.';
  }
}

/** Point on the cubic curve from a site (t=0) to the server (t=1). */
function along(a, b, t) {
  const my = (a.y + b.y) / 2;
  const u = 1 - t;
  return {
    x: u ** 3 * a.x + 3 * u * u * t * a.x + 3 * u * t * t * b.x + t ** 3 * b.x,
    y: u ** 3 * a.y + 3 * u * u * t * my + 3 * u * t * t * my + t ** 3 * b.y,
  };
}

function Ring({ cx, cy, r, sites, amount, selected }) {
  const length = 2 * Math.PI * r;
  let start = 0;
  return sites.map((s) => {
    const seg = s.weight * length;
    const offset = start;
    start += seg;
    const shown = Math.max(0, Math.min(seg, amount * length - offset) - 3);
    return (
      <circle key={s.client} cx={cx} cy={cy} r={r} fill="none" strokeWidth="10"
        stroke={selected === s.client ? '#ffffff' : '#ff5a1f'} strokeDasharray={`${shown} ${length}`}
        strokeDashoffset={-offset} transform={`rotate(-90 ${cx} ${cy})`} />
    );
  });
}

function Scene({ narrow, sites, round, phase, t, selected, onSelect, mix }) {
  const W = narrow ? 380 : 760;
  const H = narrow ? 470 : 440;
  const hub = { x: W / 2, y: narrow ? 100 : 98 };
  const r = narrow ? 58 : 64;
  const cardW = narrow ? 68 : 134;
  const cardY = narrow ? 335 : 300;
  const cardH = 118;
  const xs = [0, 1, 2, 3, 4].map((i) => (W / 5) * (i + 0.5));
  const end = { x: hub.x, y: hub.y + r + 10 };
  const ringAmount = phase === 'train' ? 0 : phase === 'send' ? 0 : phase === 'combine' ? t : 1;
  const click = (what) => ({
    role: 'button', tabIndex: 0, style: { cursor: 'pointer' },
    onClick: () => onSelect(what),
    onKeyDown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelect(what); } },
  });
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="block w-full select-none" aria-label="Five sites connected to one server">
      {xs.map((x, i) => {
        const a = { x, y: cardY };
        const my = (a.y + end.y) / 2;
        const active = phase === 'send' || phase === 'return';
        return (
          <path key={i} d={`M${a.x},${a.y} C${a.x},${my} ${end.x},${my} ${end.x},${end.y}`} fill="none"
            stroke={selected === i + 1 ? '#ffffff' : active ? '#6b6b76' : '#34343c'} strokeWidth="2" />
        );
      })}

      <g {...click('server')} aria-label="Server. Show how models are combined">
        <circle cx={hub.x} cy={hub.y} r={r + 14} fill="#050506" opacity="0.01" />
        <circle cx={hub.x} cy={hub.y} r={r} fill="#0c0c0e" stroke="#2c2c33" strokeWidth="10" />
        {selected === 'server' && <circle cx={hub.x} cy={hub.y} r={r + 9} fill="none" stroke="#fff" strokeWidth="2" />}
        <Ring cx={hub.x} cy={hub.y} r={r} sites={sites} amount={ringAmount} selected={selected} />
        <text x={hub.x} y={hub.y - 12} textAnchor="middle" fill="#fff" fontSize="17" fontWeight="700" fontFamily="Montserrat Variable">Server</text>
        <text x={hub.x} y={hub.y + 10} textAnchor="middle" fill="#b0b0b9" fontSize="13">Round {round.round} of 10</text>
        <text x={hub.x} y={hub.y + 30} textAnchor="middle" fill="#b0b0b9" fontSize="13">{ringAmount === 1 ? `Score ${round.macroF1.toFixed(3)}` : ' '}</text>
      </g>

      {sites.map((s, i) => {
        const x = xs[i] - cardW / 2;
        const inner = cardW - (narrow ? 14 : 28);
        const site = mix.find((m) => m.client === s.client);
        const attackShare = site ? 1 - (site.classes[BENIGN] ?? 0) / site.trainRows : 0;
        const left = x + (cardW - inner) / 2;
        const progress = phase === 'train' ? t : 1;
        return (
          <g key={s.client} {...click(s.client)} aria-label={`Site ${s.client}. Show its data`}>
            <rect x={x} y={cardY} width={cardW} height={cardH} rx="10" fill="#0c0c0e" stroke={selected === s.client ? '#fff' : '#3a3a43'} strokeWidth={selected === s.client ? 2 : 1} />
            <text x={left} y={cardY + 26} fill="#fff" fontSize={narrow ? 14 : 16} fontWeight="700" fontFamily="Montserrat Variable">Site {s.client}</text>
            <text x={left} y={cardY + 46} fill="#b0b0b9" fontSize={narrow ? 12 : 13}>{narrow ? pct(attackShare, 0) : `${pct(attackShare, 0)} attacks`}</text>
            {narrow && <text x={left} y={cardY + 61} fill="#b0b0b9" fontSize={narrow ? 12 : 13}>attacks</text>}
            <rect x={left} y={cardY + 70} width={inner} height="8" rx="2" fill="#5b5b66" />
            <rect x={left} y={cardY + 70} width={Math.max(2, inner * attackShare)} height="8" rx="2" fill="#ff5a1f" />
            <text x={left} y={cardY + 96} fill="#b0b0b9" fontSize={narrow ? 12 : 13}>{phase === 'train' ? 'Training' : narrow ? 'Ready' : 'Model ready'}</text>
            <rect x={left} y={cardY + 103} width={inner} height="4" rx="2" fill="#2c2c33" />
            <rect x={left} y={cardY + 103} width={inner * progress} height="4" rx="2" fill="#fff" />
          </g>
        );
      })}

      {(phase === 'send' || phase === 'return') && sites.map((s, i) => {
        const k = t * t * (3 - 2 * t);
        const p = along({ x: xs[i], y: cardY }, end, phase === 'send' ? k : 1 - k);
        const size = phase === 'send' ? 5 + 26 * Math.sqrt(s.weight) * (narrow ? 0.55 : 0.8) : narrow ? 8 : 11;
        return <circle key={s.client} cx={p.x} cy={p.y} r={size} fill={phase === 'send' ? '#ff5a1f' : '#fff'} stroke="#050506" strokeWidth="2" pointerEvents="none" />;
      })}
    </svg>
  );
}

function ScoreLine({ rounds, current }) {
  const W = 320;
  const H = 110;
  const x = (r) => 8 + ((W - 16) * r) / 10;
  const y = (v) => H - 22 - (H - 40) * v;
  const now = rounds[current];
  return (
    <figure className="mt-5">
      <figcaption className="text-sm text-dim">Score on unseen traffic after each round (macro-F1, 0 to 1)</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 w-full" role="img" aria-label={`Score rises from ${rounds[0].macroF1.toFixed(3)} before training to ${rounds[10].macroF1.toFixed(3)} after round 10`}>
        <line x1="8" x2={W - 8} y1={y(0)} y2={y(0)} stroke="#2c2c33" />
        <polyline fill="none" stroke="#ff5a1f" strokeWidth="2" strokeLinejoin="round" points={rounds.map((r) => `${x(r.round)},${y(r.macroF1)}`).join(' ')} />
        <circle cx={x(current)} cy={y(now.macroF1)} r="5" fill="#fff" stroke="#0c0c0e" strokeWidth="2" />
        <text x={Math.min(Math.max(x(current), 24), W - 24)} y={y(now.macroF1) - 12} textAnchor="middle" fill="#fff" fontSize="13" fontWeight="600">{now.macroF1.toFixed(3)}</text>
        <text x="8" y={H - 6} fill="#85858f" fontSize="11">Start</text>
        <text x={W - 8} y={H - 6} textAnchor="end" fill="#85858f" fontSize="11">Round 10</text>
      </svg>
    </figure>
  );
}

function Details({ selected, round, rounds, mix, rule, model }) {
  if (selected === 'server') {
    const biggest = Math.max(...round.sites.map((s) => s.weight));
    return (
      <>
        <h3 className="text-xl">How the server blends them</h3>
        <p className="mt-2 text-dim">
          {rule === 'quality_aware'
            ? 'A site counts for more if it has more traffic and if its model did well on traffic it held back. A weak score lowers its say.'
            : 'A site counts for more if it has more traffic. This is the standard method, called FedAvg.'}
        </p>
        <ul className="mt-4 space-y-2.5">
          {round.sites.map((s) => (
            <li key={s.client} className="grid grid-cols-[3.5rem_1fr_3.5rem] items-center gap-3 text-sm">
              <span>Site {s.client}</span>
              <span className="h-2 rounded-full bg-raised"><span className="block h-full rounded-full bg-ember" style={{ width: pct(s.weight / biggest) }} /></span>
              <span className="num text-right font-medium">{pct(s.weight)}</span>
            </li>
          ))}
        </ul>
        <ScoreLine rounds={rounds} current={round.round} />
      </>
    );
  }
  const site = round.sites.find((s) => s.client === selected);
  const data = mix.find((m) => m.client === selected);
  const top = data ? Object.entries(data.classes).filter(([k]) => k !== BENIGN) : [];
  const biggest = top[0]?.[1] ?? 1;
  return (
    <>
      <h3 className="text-xl">Site {selected}</h3>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
        {[
          ['Connections it holds', data ? count(data.trainRows) : 'unknown'],
          ['Used in this run', count(site.rows)],
          ['Made-up examples', count(site.synthetic)],
          ['Score on its own held-back data', site.valMacroF1.toFixed(3)],
          ['Its say in the blend', pct(site.weight)],
          ['Numbers it sends', count(model.parameters)],
        ].map(([k, v]) => <div key={k}><dt className="text-faint">{k}</dt><dd className="num mt-0.5 text-base font-medium">{v}</dd></div>)}
      </dl>
      <h4 className="mt-5 font-semibold">Attacks it has seen most</h4>
      <ul className="mt-2 space-y-2 text-sm">
        {top.slice(0, 5).map(([k, n]) => (
          <li key={k}>
            <div className="flex justify-between gap-3"><span>{label(k)}</span><span className="num text-dim">{count(n)}</span></div>
            <div className="mt-1 h-1.5 rounded-full bg-raised"><div className="h-full min-w-[2px] rounded-full bg-ember" style={{ width: pct(n / biggest) }} /></div>
          </li>
        ))}
      </ul>
      {top.length > 5 && <p className="mt-3 text-sm text-faint">Rarest here: {label(top[top.length - 1][0])}, only {count(top[top.length - 1][1])}.</p>}
    </>
  );
}

export default function LearningScene({ replay }) {
  const narrow = useMedia('(max-width: 640px)');
  const still = useReducedMotion();
  const [rule, setRule] = useState('quality_aware');
  const [playing, setPlaying] = useState(!still);
  const [selected, setSelected] = useState('server');
  // step counts phases from the start of round 1; t is progress through the current phase.
  const [{ step, t }, setClock] = useState({ step: 0, t: still ? 1 : 0 });
  const box = useRef(null);
  const visible = useRef(true);

  useEffect(() => {
    const io = new IntersectionObserver(([e]) => { visible.current = e.isIntersecting; });
    io.observe(box.current);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    if (!playing) return undefined;
    let last = performance.now();
    let frame = requestAnimationFrame(function tick(now) {
      const dt = Math.min(now - last, 1000);
      last = now;
      if (visible.current) {
        setClock((c) => {
          const next = c.t + dt / PHASES[c.step % 4].ms;
          if (next < 1) return { ...c, t: next };
          return { step: (c.step + 1) % 40, t: 0 };
        });
      }
      frame = requestAnimationFrame(tick);
    });
    return () => cancelAnimationFrame(frame);
  }, [playing]);

  const run = replay.runs[rule];
  const roundNo = Math.floor(step / 4) + 1;
  const round = run.rounds[roundNo];
  const phase = PHASES[step % 4];
  const jump = (n) => { setPlaying(false); setClock({ step: (n + 40) % 40, t: 1 }); };

  return (
    <div ref={box} className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_21rem] lg:items-start">
      <section className="panel min-w-0 overflow-hidden" aria-label="Training animation">
        <div className="border-b border-line p-5" aria-live={playing ? 'off' : 'polite'}>
          <h3 className="text-xl">{(step % 4) + 1}. {phase.title}</h3>
          <p className="mt-1 min-h-[4.5rem] text-dim sm:min-h-[3rem]">{phaseText(phase.id, round, replay.model)}</p>
        </div>
        <div className="p-3 sm:p-6">
          <Scene narrow={narrow} sites={round.sites} round={round} phase={phase.id} t={t} selected={selected} onSelect={setSelected} mix={replay.sites} />
        </div>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3 border-t border-line p-4">
          <div className="flex gap-2">
            <button type="button" className="btn-quiet w-11 px-0" aria-label="Previous step" onClick={() => jump(step - 1)}><ChevronLeft className="h-5 w-5" /></button>
            <button type="button" className="btn-primary w-28 px-0" onClick={() => setPlaying((p) => !p)}>{playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}{playing ? 'Pause' : 'Play'}</button>
            <button type="button" className="btn-quiet w-11 px-0" aria-label="Next step" onClick={() => jump(step + 1)}><ChevronRight className="h-5 w-5" /></button>
          </div>
          <label className="flex min-w-[12rem] flex-1 items-center gap-3 text-sm text-dim">
            <span className="num w-16 shrink-0">Round {roundNo}</span>
            <input type="range" min="1" max="10" value={roundNo} onChange={(e) => jump((Number(e.target.value) - 1) * 4 + (step % 4))} className="h-11 w-full accent-[#ff5a1f]" />
          </label>
          <div role="group" aria-label="How sites are weighted" className="flex rounded-lg border border-line">
            {Object.entries(RULES).map(([k, v]) => (
              <button key={k} type="button" aria-pressed={rule === k} onClick={() => setRule(k)}
                className={`min-h-[44px] px-3.5 text-sm font-medium first:rounded-l-lg last:rounded-r-lg ${rule === k ? 'bg-raised text-white' : 'text-dim hover:text-white'}`}>{v}</button>
            ))}
          </div>
        </div>
      </section>
      <section className="panel p-5" aria-label="Details">
        <Details selected={selected} round={round} rounds={run.rounds} mix={replay.sites} rule={rule} model={replay.model} />
        <p className="mt-5 border-t border-line pt-4 text-sm text-faint">Select a site or the server to look inside it.</p>
      </section>
    </div>
  );
}
