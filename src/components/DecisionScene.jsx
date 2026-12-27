import { RotateCcw } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { useReducedMotion } from '../hooks/useMedia';
import { getFlow, getFlows } from '../lib/api';
import { BENIGN, label, outcome } from '../lib/attacks';
import { bytes, duration, pct, reading } from '../lib/format';
import { Failed, Loading } from './Status';
import { OUTCOMES } from './Verdict';

const EXAMPLES = [BENIGN, 'DDoS', 'PortScan', 'SSH-Patator', 'Bot', 'Web Attack - XSS'];

const STAGES = [
  { title: 'A connection', text: 'Two machines talk. We record the shape of the conversation, never its content.' },
  { title: '70 readings', text: 'Each square is one measurement compared with average traffic. Orange is higher than usual, blue is lower.' },
  { title: '128 neurons', text: 'Each square is a pattern the model learned to look for. Brighter means it found more of that pattern.' },
  { title: 'The verdict', text: 'The patterns add up to a score for each kind of traffic. The highest one wins.' },
];

function readingColour(v) {
  const k = Math.min(1, Math.abs(v) / 2.5);
  return v >= 0 ? `rgba(242,96,12,${0.1 + 0.9 * k})` : `rgba(59,130,246,${0.1 + 0.9 * k})`;
}

function Grid({ cells, columns, shown }) {
  const [hover, setHover] = useState(null);
  return (
    <div>
      <div className="grid gap-[3px]" style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }} onPointerLeave={() => setHover(null)}>
        {cells.map((c, i) => (
          <div key={i} title={c.title} onPointerEnter={() => setHover(c.title)} className="aspect-square rounded-[2px] bg-raised">
            <div className="h-full w-full rounded-[2px] transition-opacity duration-300 hover:outline hover:outline-1 hover:outline-white" style={{ background: c.colour, opacity: shown ? 1 : 0, transitionDelay: shown ? `${i * 6}ms` : '0ms' }} />
          </div>
        ))}
      </div>
      <p className="num mt-2 min-h-[2.5rem] text-sm text-faint">{hover ?? 'Point at a square to read it.'}</p>
    </div>
  );
}

export default function DecisionScene() {
  const still = useReducedMotion();
  const [kind, setKind] = useState('DDoS');
  const [turn, setTurn] = useState(0);
  const [flow, setFlow] = useState(null);
  const [error, setError] = useState(null);
  const [stage, setStage] = useState(0);

  useEffect(() => {
    let live = true;
    setError(null);
    (async () => {
      try {
        const d = await getFlows({ attack: kind, start: turn, count: 1 });
        const full = await getFlow(d.flows[0].id);
        if (!live) return;
        setFlow(full);
        setStage(still ? 3 : 0);
      } catch (e) {
        if (live) setError(e.message);
      }
    })();
    return () => { live = false; };
  }, [kind, turn, still]);

  useEffect(() => {
    if (!flow || stage >= 3) return undefined;
    const timer = setTimeout(() => setStage((s) => s + 1), 1300);
    return () => clearTimeout(timer);
  }, [flow, stage]);

  const readings = useMemo(() => {
    if (!flow) return [];
    const names = Object.keys(flow.features);
    return names.map((n, i) => ({ title: `${n}: ${reading(flow.features[n])}`, colour: readingColour(flow.scaled[i]) }));
  }, [flow]);
  const neurons = useMemo(() => {
    if (!flow) return [];
    const max = Math.max(...flow.hidden, 1e-9);
    return flow.hidden.map((v, i) => ({ title: `Neuron ${i + 1}: ${v.toFixed(2)}`, colour: `rgba(255,140,50,${v / max})` }));
  }, [flow]);

  const result = flow && OUTCOMES[outcome(flow)];
  return (
    <div>
      <div className="flex flex-wrap gap-2.5" role="group" aria-label="Choose recorded traffic">
        {EXAMPLES.map((k) => (
          <button key={k} type="button" aria-pressed={kind === k} onClick={() => { setKind(k); setTurn(0); }}
            className={`min-h-[44px] rounded-lg border px-4 text-sm font-medium ${kind === k ? 'border-white bg-raised' : 'border-line bg-panel text-dim hover:border-ember hover:text-white'}`}>
            {k === BENIGN ? 'Normal traffic' : label(k)}
          </button>
        ))}
        <button type="button" onClick={() => setTurn((n) => n + 1)} className="inline-flex min-h-[44px] items-center gap-2 px-3 text-sm font-medium text-dim hover:text-white">
          <RotateCcw className="h-4 w-4" /> Try another one
        </button>
      </div>
      {error && <div className="mt-6"><Failed message={error} retry={() => setTurn((n) => n + 1)} /></div>}
      {!flow && !error && <div className="mt-6"><Loading /></div>}
      {flow && (
        <ol className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-[1fr_1.1fr_1.5fr_1.3fr]">
          {STAGES.map((s, i) => (
            <li key={s.title} className={`panel p-5 transition-colors duration-500 ${stage === i ? 'border-ember' : ''}`}>
              <h3 className="text-lg">{i + 1}. {s.title}</h3>
              <p className="mb-4 mt-1 text-sm text-dim md:min-h-[5rem]">{s.text}</p>
              {i === 0 && (
                <dl className="space-y-3 text-sm">
                  {[
                    ['Going to', flow.service ? `${flow.service}, port ${flow.port}` : `Port ${flow.port}`],
                    ['Lasted', duration(flow.durationMs)], ['Packets', flow.packets.toLocaleString()], ['Data moved', bytes(flow.bytes)],
                  ].map(([k, v]) => <div key={k} className="flex justify-between gap-3 border-b border-line pb-2"><dt className="text-faint">{k}</dt><dd className="num font-medium">{v}</dd></div>)}
                </dl>
              )}
              {i === 1 && <Grid cells={readings} columns={10} shown={stage >= 1} />}
              {i === 2 && <Grid cells={neurons} columns={16} shown={stage >= 2} />}
              {i === 3 && (
                <div className={`transition-opacity duration-500 ${stage >= 3 ? 'opacity-100' : 'opacity-0'}`} aria-hidden={stage < 3}>
                  <p className={`flex items-center gap-2 text-sm font-semibold ${result.tone}`}><result.Icon className="h-4 w-4" />{result.text}</p>
                  <p className="mt-1 font-display text-2xl font-bold">{label(flow.verdict)}</p>
                  <ul className="mt-4 space-y-2.5 text-sm">
                    {flow.probabilities.slice(0, 4).map((p) => (
                      <li key={p.label}>
                        <div className="flex justify-between gap-3"><span>{label(p.label)}</span><span className="num text-dim">{pct(p.probability)}</span></div>
                        <div className="mt-1 h-1.5 rounded-full bg-raised"><div className="h-full rounded-full bg-ember" style={{ width: pct(p.probability) }} /></div>
                      </li>
                    ))}
                  </ul>
                  <p className="mt-4 text-sm text-dim">The recording says: {label(flow.actual)}.</p>
                </div>
              )}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
