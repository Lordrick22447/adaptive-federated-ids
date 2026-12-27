import { ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import Horizon from '../components/Horizon';
import Verdict from '../components/Verdict';
import { Failed, Loading } from '../components/Status';
import { useApi } from '../hooks/useApi';
import { useTraffic } from '../hooks/useTraffic';
import { getDetector } from '../lib/api';
import { ATTACKS, BENIGN } from '../lib/attacks';
import { count, pct } from '../lib/format';

function LiveStrip() {
  const { flows, error } = useTraffic({ interval: 1100 });
  return (
    <section className="border-y border-white/10 bg-panel" aria-label="Detector running on recorded traffic">
      <div className="page flex flex-col gap-4 py-6 lg:flex-row lg:items-center lg:gap-10">
        <p className="shrink-0 font-display font-bold">The detector, running now</p>
        {error ? <p className="flex-1 text-dim">{error}</p> : (
          <ul className="grid min-h-[3rem] flex-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {flows.slice(0, 3).map((f, i) => (
              <li key={f.key} className={`arrive text-sm ${i === 1 ? 'hidden sm:block' : ''} ${i === 2 ? 'hidden lg:block' : ''}`}>
                <Verdict flow={f} />
                <span className="num pl-6 text-faint">{f.service ?? 'Port'} {f.port}</span>
              </li>
            ))}
          </ul>
        )}
        <Link to="/detect" className="inline-flex min-h-[44px] shrink-0 items-center gap-2 font-semibold text-white hover:text-ember">
          Open live detection <ArrowRight className="h-4 w-4 text-ember" />
        </Link>
      </div>
    </section>
  );
}

const STORY = [
  {
    title: 'It reads how traffic behaves, not what it says',
    body: 'Every connection becomes 70 measurements: how long it lasted, how many packets, how big, how fast. No message content is needed to spot an attack.',
  },
  {
    title: 'It learns from five networks at once',
    body: 'One organisation sees few attacks. Five see many more. Each trains the same model on its own traffic, so all of them learn from what any of them has seen.',
  },
  {
    title: 'The traffic never leaves home',
    body: 'Only the model\'s numbers travel to the server and back. The records behind them stay inside each organisation.',
  },
];

function Coverage({ detector }) {
  const tested = detector.classes.filter((c) => c.name !== BENIGN && c.flows > 0)
    .sort((a, b) => b.flagged / b.flows - a.flagged / a.flows);
  const untested = detector.classes.filter((c) => c.flows === 0);
  return (
    <>
      <ul className="grid gap-x-12 md:grid-cols-2">
        {tested.map((c) => (
          <li key={c.name} className="border-t border-line py-5">
            <div className="flex items-baseline justify-between gap-4">
              <h3 className="text-lg">{ATTACKS[c.name].name}</h3>
              <span className="num shrink-0 font-semibold">{pct(c.flagged / c.flows, 0)}</span>
            </div>
            <p className="mt-1 text-dim">{ATTACKS[c.name].what}</p>
            <div className="mt-3 h-1.5 rounded-full bg-raised" aria-hidden="true">
              <div className="h-full rounded-full bg-ember" style={{ width: pct(c.flagged / c.flows) }} />
            </div>
            <p className="num mt-2 text-sm text-faint">
              {count(c.flagged)} of {count(c.flows)} raised an alert
              {c.named === 0 && ', but always under the wrong attack name'}
            </p>
          </li>
        ))}
      </ul>
      {untested.length > 0 && (
        <p className="mt-8 max-w-3xl text-dim">
          Not tested: {untested.map((c) => ATTACKS[c.name].name).join(', ')}. The model knows these names, but the test
          traffic contains none of them, so we cannot say how well it finds them.
        </p>
      )}
    </>
  );
}

export default function Home() {
  const { data, error, loading, retry } = useApi(getDetector);
  return (
    <>
      <section className="relative overflow-hidden lg:min-h-[40rem]">
        <Horizon className="h-64 w-full sm:h-80 lg:absolute lg:inset-0 lg:h-full" />
        <div className="page relative pb-16 pt-8 lg:pt-28">
          <h1 className="max-w-2xl text-[2.6rem] font-extrabold leading-[1.05] sm:text-6xl">
            Catch the attack. Keep your <span className="heat">data.</span>
          </h1>
          <p className="mt-6 max-w-lg text-lg text-white/90">
            FedIDS is an intrusion detector trained by five simulated organisations together, without any of them handing over
            their network traffic.
          </p>
          <div className="mt-8 flex flex-wrap gap-4">
            <Link to="/detect" className="btn-primary">Watch it detect</Link>
            <Link to="/how-it-works" className="btn-quiet bg-ink/60">See how it works</Link>
          </div>
        </div>
      </section>

      <LiveStrip />

      <section className="page py-24">
        <h2 className="max-w-3xl text-3xl sm:text-4xl">
          Attackers share what works. Defenders usually can&apos;t.
        </h2>
        <p className="mt-5 max-w-2xl text-lg text-dim">
          Network traffic is private, so organisations rarely pool it, and each one trains its defences on only the
          attacks it has met. FedIDS lets them learn together anyway.
        </p>
        <div className="mt-14 grid gap-10 md:grid-cols-3">
          {STORY.map((s) => (
            <div key={s.title} className="border-t-2 border-ember pt-5">
              <h3 className="text-xl">{s.title}</h3>
              <p className="mt-3 text-dim">{s.body}</p>
            </div>
          ))}
        </div>
        <Link to="/how-it-works" className="mt-10 inline-flex min-h-[44px] items-center gap-2 font-semibold hover:text-ember">
          Step through it yourself <ArrowRight className="h-4 w-4 text-ember" />
        </Link>
      </section>

      <section className="border-y border-white/10 bg-panel">
        <div className="page py-24">
          {loading && <Loading>Checking 50,000 recorded connections…</Loading>}
          {error && <Failed message={error} retry={retry} />}
          {data && (
            <>
              <h2 className="max-w-3xl text-3xl sm:text-4xl">
                It raised an alert on <span className="heat">{pct(data.attacksFlagged / data.attacks)}</span> of attacks
              </h2>
              <p className="mt-5 max-w-2xl text-lg text-dim">
                Tested on {count(data.flows)} recorded connections{data.heldOut && ' it had never seen'}. It also raised
                a false alarm on {pct(data.falseAlarms / data.benign)} of normal traffic. How each attack did:
              </p>
              <div className="mt-12"><Coverage detector={data} /></div>
            </>
          )}
        </div>
      </section>

      <section className="page pt-24">
        <h2 className="max-w-2xl text-3xl sm:text-4xl">Send it an attack and see what happens</h2>
        <p className="mt-5 max-w-xl text-lg text-dim">
          Pick a recorded attack, drop it into the traffic, and watch the model decide. Or scan a traffic file of your own.
        </p>
        <Link to="/detect" className="btn-primary mt-8">Open live detection</Link>
      </section>
    </>
  );
}
