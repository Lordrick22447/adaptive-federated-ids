import { X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { getFlow } from '../lib/api';
import { ATTACKS, BENIGN, label } from '../lib/attacks';
import { bytes, duration, pct, reading } from '../lib/format';
import { OUTCOMES } from './Verdict';

const TRUTH = {
  caught: (f) => (f.verdict === f.actual ? 'Correct. The recording confirms this attack.' : `It was an attack, but really ${label(f.actual)}.`),
  missed: (f) => `The model got this wrong. The recording says it was ${label(f.actual)}.`,
  'false-alarm': () => 'The model got this wrong. The recording says it was normal traffic.',
  normal: () => 'Correct. The recording says it was normal traffic.',
};

/** Everything the model saw and decided for one flow. Pass `flow` from the stream. */
export default function FlowInspector({ flow, onClose }) {
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    let live = true;
    setError(null);
    getFlow(flow.id).then((d) => live && setDetail(d), (e) => live && setError(e.message));
    return () => { live = false; };
  }, [flow.id]);

  const { Icon, tone, text } = OUTCOMES[flow.outcome];
  const about = ATTACKS[flow.verdict];
  const ready = detail?.id === flow.id ? detail : null;
  const biggest = ready?.reasons[0]?.contribution ?? 1;
  return (
    <section className="panel p-5" aria-label="Selected connection">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className={`flex items-center gap-2 font-semibold ${tone}`}><Icon className="h-5 w-5" aria-hidden="true" />{text}</p>
          <h2 className="mt-2 text-2xl">{label(flow.verdict)}</h2>
        </div>
        <button type="button" onClick={onClose} aria-label="Close details" className="-mr-2 -mt-2 flex h-11 w-11 items-center justify-center text-dim hover:text-white"><X className="h-5 w-5" /></button>
      </div>
      <p className="mt-1 text-dim">The model is {pct(flow.confidence, 0)} sure. {TRUTH[flow.outcome](flow)}</p>

      <dl className="mt-5 grid grid-cols-2 gap-x-4 gap-y-3 border-y border-line py-4 text-sm">
        {[
          ['Going to', flow.service ? `${flow.service} (port ${flow.port})` : `Port ${flow.port}`],
          ['Lasted', duration(flow.durationMs)],
          ['Packets', flow.packets.toLocaleString()],
          ['Data moved', bytes(flow.bytes)],
        ].map(([k, v]) => <div key={k}><dt className="text-faint">{k}</dt><dd className="num mt-0.5 font-medium">{v}</dd></div>)}
      </dl>

      <h3 className="mt-5 text-base">Why it decided this</h3>
      {error && <p className="mt-2 text-amber">{error}</p>}
      {!ready && !error && <p className="mt-2 h-52 animate-pulse text-dim">Working it out…</p>}
      {ready && (
        <>
          <p className="mt-1 text-sm text-dim">
            The readings that pushed it hardest towards {label(ready.verdict)} rather than {label(ready.comparedWith)}.
          </p>
          <ul className="mt-3 space-y-3">
            {ready.reasons.slice(0, 5).map((r) => (
              <li key={r.feature} className="text-sm">
                <div className="flex justify-between gap-3"><span>{r.feature}</span><span className="num shrink-0 font-medium">{reading(r.value)}</span></div>
                <div className="mt-1 h-1.5 rounded-full bg-raised" aria-hidden="true"><div className="h-full rounded-full bg-ember" style={{ width: `${(100 * r.contribution) / biggest}%` }} /></div>
                <p className="num mt-1 text-faint">Average is {reading(r.average)}</p>
              </li>
            ))}
          </ul>
        </>
      )}
      {flow.verdict !== BENIGN && about && (
        <div className="mt-5 border-t border-line pt-4 text-sm">
          <h3 className="text-base">What to do</h3>
          <p className="mt-1 text-dim">{about.what} {about.action}</p>
        </div>
      )}
    </section>
  );
}
