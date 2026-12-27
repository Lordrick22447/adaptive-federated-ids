import { Pause, Play } from 'lucide-react';
import { useCallback, useRef, useState } from 'react';
import FlowInspector from '../components/FlowInspector';
import { Failed } from '../components/Status';
import TrafficLane, { GATE_MS } from '../components/TrafficLane';
import Verdict from '../components/Verdict';
import { useApi } from '../hooks/useApi';
import { useTraffic } from '../hooks/useTraffic';
import { getDetector } from '../lib/api';
import { ATTACKS, BENIGN } from '../lib/attacks';
import { bytes, count, duration, pct } from '../lib/format';

const SPEEDS = [{ label: 'Slow', ms: 1100 }, { label: 'Normal', ms: 450 }, { label: 'Fast', ms: 130 }];

function Tally({ totals }) {
  const attacks = totals.caught + totals.missed;
  const items = [
    ['Connections checked', count(totals.checked)],
    ['Attacks caught', attacks ? `${count(totals.caught)} of ${count(attacks)}` : '0'],
    ['Attacks missed', count(totals.missed)],
    ['False alarms', count(totals['false-alarm'])],
  ];
  return (
    <dl className="grid grid-cols-2 gap-x-6 gap-y-4 border-b border-line p-5 sm:grid-cols-4">
      {items.map(([k, v]) => (
        <div key={k} className="flex flex-col-reverse justify-end"><dt className="text-sm text-dim">{k}</dt><dd className="num font-display text-2xl font-bold">{v}</dd></div>
      ))}
    </dl>
  );
}

function Live() {
  const { data: detector } = useApi(getDetector);
  const [paused, setPaused] = useState(false);
  const [speed, setSpeed] = useState(450);
  const [alertsOnly, setAlertsOnly] = useState(false);
  const [selected, setSelected] = useState(null);
  const [sendError, setSendError] = useState(null);
  const lane = useRef(null);
  const onEnter = useCallback((flow) => lane.current?.push(flow), []);
  // Open the first connection of an attack the user just sent.
  const onVerdict = useCallback((flow) => { if (flow.first) setSelected(flow); }, []);
  const { flows, totals, error, send } = useTraffic({ interval: speed, paused, delay: GATE_MS, onEnter, onVerdict });
  const attacks = detector?.classes.filter((c) => c.name !== BENIGN && c.flows > 0) ?? [];
  const shown = (alertsOnly ? flows.filter((f) => f.outcome !== 'normal') : flows).slice(0, 40);

  const launch = async (name) => {
    setPaused(false);
    setSendError(null);
    try {
      await send(name);
    } catch (e) {
      setSendError(e.message);
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_23rem] lg:items-start">
      <div className="min-w-0 space-y-6">
        {(error || sendError) && <Failed message={error || sendError} />}
        <section aria-labelledby="send-title">
          <h2 id="send-title" className="text-xl">Send an attack</h2>
          <p className="mt-1 text-dim">Each button drops ten recorded connections of that attack into the traffic.</p>
          <div className="mt-4 flex flex-wrap gap-2.5">
            {attacks.map((c) => (
              <button key={c.name} type="button" onClick={() => launch(c.name)} title={ATTACKS[c.name].what}
                className="min-h-[44px] rounded-lg border border-line bg-panel px-4 text-sm font-medium transition-colors hover:border-ember active:bg-raised">
                {ATTACKS[c.name].name}
              </button>
            ))}
            {!detector && <span className="min-h-[44px] text-dim">Loading the recorded attacks…</span>}
          </div>
        </section>

        <section className="panel overflow-hidden" aria-label="Live traffic">
          <Tally totals={totals} />
          <TrafficLane ref={lane} paused={paused} />
          <div className="flex flex-wrap items-center gap-3 border-t border-line px-5 py-3">
            <button type="button" className="btn-quiet px-4" onClick={() => setPaused((p) => !p)}>
              {paused ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}{paused ? 'Resume' : 'Pause'}
            </button>
            <div role="group" aria-label="Speed" className="flex rounded-lg border border-line">
              {SPEEDS.map((s) => (
                <button key={s.label} type="button" aria-pressed={speed === s.ms} onClick={() => setSpeed(s.ms)}
                  className={`min-h-[44px] px-4 text-sm font-medium first:rounded-l-lg last:rounded-r-lg ${speed === s.ms ? 'bg-raised text-white' : 'text-dim hover:text-white'}`}>
                  {s.label}
                </button>
              ))}
            </div>
          </div>
        </section>

        <section className="panel" aria-labelledby="log-title">
          <div className="flex items-center justify-between gap-4 border-b border-line px-5 py-2">
            <h2 id="log-title" className="text-lg">Connections</h2>
            <label className="flex min-h-[44px] cursor-pointer items-center gap-2 text-sm text-dim">
              <input type="checkbox" checked={alertsOnly} onChange={(e) => setAlertsOnly(e.target.checked)} className="h-4 w-4 accent-[#ff5a1f]" />
              Hide normal traffic
            </label>
          </div>
          <ul className="h-[26rem] overflow-y-auto">
            {shown.map((f) => (
              <li key={f.key} className="arrive">
                <button type="button" onClick={() => setSelected(f)} aria-pressed={selected?.key === f.key}
                  className={`num grid min-h-[44px] w-full grid-cols-[minmax(0,1fr)_auto] items-center gap-4 border-b border-line/50 px-5 text-left text-sm hover:bg-raised sm:grid-cols-[minmax(0,1fr)_8rem_5rem_5rem] ${selected?.key === f.key ? 'bg-raised' : ''}`}>
                  <Verdict flow={f} />
                  <span className="text-dim">{f.service ?? 'Port'} {f.port}</span>
                  <span className="hidden text-right text-faint sm:block">{duration(f.durationMs)}</span>
                  <span className="hidden text-right text-faint sm:block">{bytes(f.bytes)}</span>
                </button>
              </li>
            ))}
            {!shown.length && <li className="p-5 text-dim">{alertsOnly ? 'No alerts yet.' : 'Waiting for traffic…'}</li>}
          </ul>
        </section>
      </div>

      <aside className={selected
        ? 'fixed inset-x-0 bottom-0 z-30 max-h-[65vh] overflow-y-auto rounded-t-xl shadow-[0_-12px_40px_#000] lg:sticky lg:inset-auto lg:top-20 lg:z-auto lg:max-h-[calc(100vh-6rem)] lg:shadow-none'
        : 'hidden lg:block'}>
        {selected ? <FlowInspector flow={selected} onClose={() => setSelected(null)} /> : (
          <div className="panel p-5">
            <h2 className="text-xl">Look inside a decision</h2>
            <p className="mt-2 text-dim">Send an attack or pick any connection from the list to see what the model decided and why.</p>
            {detector && (
              <p className="mt-4 border-t border-line pt-4 text-sm text-faint">
                {detector.model.name}. On {count(detector.flows)} test connections it caught{' '}
                {pct(detector.attacksFlagged / detector.attacks)} of attacks, with false alarms on {pct(detector.falseAlarms / detector.benign)} of normal traffic.
              </p>
            )}
          </div>
        )}
      </aside>
    </div>
  );
}

export default function Detect() {
  return (
    <div className="page pt-10">
      <h1 className="text-4xl sm:text-5xl">Live detection</h1>
      <p className="mb-8 mt-3 max-w-3xl text-dim">
        The trained model, checking recorded traffic from a public dataset. We know the right answers, so you can see
        when it is wrong.
      </p>
      <Live />
    </div>
  );
}
