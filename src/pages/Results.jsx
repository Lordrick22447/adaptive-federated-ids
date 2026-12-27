import { useState } from 'react';
import { Failed, Loading } from '../components/Status';
import { useApi } from '../hooks/useApi';
import { getFindings } from '../lib/api';
import { ATTACKS } from '../lib/attacks';
import { count, pct } from '../lib/format';

const SERIES = [
  { key: 'fedavg', name: 'FedAvg (size only)', colour: '#3b82f6' },
  { key: 'qualityAware', name: 'Quality-aware (size × quality)', colour: '#f2600c' },
];
const METHOD = {
  'none/reference': ['No help', 'Rare attacks left as they are'],
  'class_weights/ablation': ['Class weights', 'Mistakes on rare attacks cost more'],
  'none/step_matched_control': ['Longer training', 'As many training steps as SMOTE, no new rows'],
  'smote/ablation': ['SMOTE', 'Made-up examples of rare attacks'],
  'smote+class_weights/ablation': ['SMOTE and class weights', 'Both at once'],
};
const SPLIT = { 0.1: 'Very uneven', 0.5: 'Uneven', 10: 'Nearly even' };

function Legend() {
  return (
    <ul className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-dim">
      {SERIES.map((s) => <li key={s.key} className="flex items-center gap-2"><span className="h-3 w-3 rounded-sm" style={{ background: s.colour }} />{s.name}</li>)}
    </ul>
  );
}

function Axis() {
  return <div className="num mt-2 flex justify-between text-xs text-faint" aria-hidden="true">{['0', '0.2', '0.4', '0.6', '0.8', '1'].map((v) => <span key={v}>{v}</span>)}</div>;
}

function MethodChart({ rows, centralised }) {
  return (
    <figure className="panel p-5 sm:p-7">
      <figcaption className="mb-5 flex flex-wrap justify-between gap-3"><span className="font-semibold">Average score across attack types (macro-F1)</span><Legend /></figcaption>
      <div className="space-y-5">
        {rows.map((r) => {
          const [name, what] = METHOD[`${r.balancing}/${r.experiment}`] ?? [r.label, ''];
          return (
            <div key={r.label} className="grid gap-2 sm:grid-cols-[14rem_1fr] sm:items-center sm:gap-6">
              <div><p className="font-medium">{name}</p><p className="text-sm text-faint">{what}</p></div>
              <div className="space-y-0.5">
                {SERIES.map((s) => (
                  <div key={s.key} className="relative h-5" title={`${s.name}: ${r[s.key].mean.toFixed(4)} ± ${r[s.key].std.toFixed(4)} over ${r[s.key].runs} runs, ${pct(r[s.key].accuracy)} of connections correct`}>
                    <div className="absolute inset-y-0 left-0 rounded-r" style={{ width: pct(r[s.key].mean), background: s.colour }} />
                    <span className="num absolute top-1/2 -translate-y-1/2 pl-2 text-sm font-medium" style={{ left: pct(r[s.key].mean) }}>{r[s.key].mean.toFixed(3)}</span>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
      <div className="sm:pl-[15.5rem]"><Axis /></div>
      {centralised && (
        <p className="mt-5 border-t border-line pt-4 text-sm text-dim">
          For comparison, one model trained on everyone&apos;s traffic in one place scored {centralised.mean.toFixed(3)}. It
          got {pct(centralised.accuracy)} of connections right. It had no help with rare attacks.
        </p>
      )}
    </figure>
  );
}

function SiteChart({ data }) {
  const rows = Object.entries(data.models);
  return (
    <figure className="panel p-5 sm:p-7">
      <figcaption className="mb-5 font-semibold">Average score across attack types (macro-F1), over {data.seeds.length} training runs</figcaption>
      <div className="space-y-4">
        {rows.map(([id, m]) => {
          const name = id === 'global' ? 'Global model' : `Site ${id.split('-')[1]} alone`;
          return (
            <div key={id} className="grid gap-1.5 sm:grid-cols-[14rem_1fr] sm:items-center sm:gap-6">
              <div>
                <p className="font-medium">{name}</p>
                <p className="num text-sm text-faint">{pct(m.caught.mean)} of attacks caught, {pct(m.falseAlarms.mean)} false alarms</p>
              </div>
              <div className="relative h-5" title={`${name}: ${m.macroF1.mean.toFixed(4)} ± ${m.macroF1.std.toFixed(4)}`}>
                <div className="absolute inset-y-0 left-0 rounded-r" style={{ width: pct(m.macroF1.mean), background: id === 'global' ? '#f2600c' : '#6b6b76' }} />
                <span className="num absolute top-1/2 -translate-y-1/2 whitespace-nowrap pl-2 text-sm font-medium" style={{ left: pct(m.macroF1.mean) }}>
                  {m.macroF1.mean.toFixed(3)} <span className="font-normal text-faint">± {m.macroF1.std.toFixed(3)}</span>
                </span>
              </div>
            </div>
          );
        })}
      </div>
      <div className="sm:pl-[15.5rem]"><Axis /></div>
    </figure>
  );
}

function SplitChart({ rows }) {
  const [tip, setTip] = useState(null);
  return (
    <figure className="panel p-5 sm:p-7">
      <figcaption className="mb-6 flex flex-wrap justify-between gap-3"><span className="font-semibold">Score for each way of splitting the data (macro-F1)</span><Legend /></figcaption>
      <div className="space-y-6">
        {rows.map((r) => (
          <div key={r.alpha} className="grid gap-2 sm:grid-cols-[14rem_1fr] sm:items-center sm:gap-6">
            <div><p className="font-medium">{SPLIT[r.alpha] ?? `Alpha ${r.alpha}`}</p><p className="num text-sm text-faint">alpha {r.alpha}, average {r.pooled.fedavg.mean.toFixed(2)}</p></div>
            <div className="space-y-3">
              {SERIES.map((s) => (
                <div key={s.key} className="relative h-4">
                  <div className="absolute inset-x-0 top-1/2 h-px bg-line" />
                  {r[s.key].map((p) => {
                    const text = `${s.name}, split ${p.partitionSeed}: ${p.mean.toFixed(3)}`;
                    return (
                      <button key={p.partitionSeed} type="button" aria-label={text} title={text} onPointerEnter={() => setTip(text)} onFocus={() => setTip(text)}
                        className="absolute top-1/2 h-6 w-6 -translate-x-1/2 -translate-y-1/2" style={{ left: pct(p.mean) }}>
                        <span className="mx-auto block h-3 w-3 rounded-full ring-2 ring-panel" style={{ background: s.colour }} />
                      </button>
                    );
                  })}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
      <div className="sm:pl-[15.5rem]"><Axis /></div>
      <p className="num mt-4 min-h-[1.5rem] text-sm text-dim">{tip ?? 'Each dot is one random split, averaged over three runs. Point at one for its score.'}</p>
    </figure>
  );
}

function Finding({ title, children, chart }) {
  return (
    <section className="mt-20">
      <h2 className="max-w-3xl text-3xl">{title}</h2>
      <div className="mt-4 max-w-2xl space-y-3 text-dim">{children}</div>
      {chart && <div className="mt-8">{chart}</div>}
    </section>
  );
}

export default function Results() {
  const { data, error, loading, retry } = useApi(getFindings);
  if (loading) return <div className="page pt-12"><Loading className="h-[30rem]" /></div>;
  if (error) return <div className="page pt-12"><Failed message={error} retry={retry} /></div>;

  const find = (balancing, experiment) => data.balancing.find((b) => b.balancing === balancing && b.experiment === experiment).fedavg.mean;
  const none = find('none', 'reference');
  const longer = find('none', 'step_matched_control');
  const smote = find('smote', 'ablation');
  const q = data.qualityVsFedavg;
  const uneven = data.heterogeneity[0];
  const range = uneven.fedavg.map((p) => p.mean);
  const alone = data.siteComparison;
  const runs = alone?.seeds.length;
  const beaten = alone && Object.values(alone.globalMinusSite).filter((s) => s.globalHigherIn === runs).length;
  const better = alone && Object.entries(alone.globalMinusSite).filter(([, s]) => s.globalHigherIn === 0).map(([k]) => `Site ${k.split('-')[1]}`);
  const second = alone?.secondCheckOnGlobal;

  return (
    <div className="page pt-12">
      <h1 className="text-4xl sm:text-5xl">What we found</h1>
      <p className="mt-4 max-w-2xl text-lg text-dim">
        We trained the detector many different ways and scored each one on the same {count(data.testRows)} connections it
        had never seen. The score treats every attack type equally, so rare attacks matter as much as common ones. 1 is perfect.
      </p>

      <Finding title="Giving rare attacks extra practice helped most" chart={<MethodChart rows={data.balancing} centralised={data.centralised} />}>
        <p>
          Adding made-up examples of rare attacks (SMOTE) lifted the score from {none.toFixed(2)} to {smote.toFixed(2)}. That
          also means more training, so we tested longer training alone: it reached {longer.toFixed(2)}, about{' '}
          {pct((longer - none) / (smote - none), 0)} of the gain. The rest comes from SMOTE itself.
        </p>
        <p>Adding class weights on top made things worse, not better.</p>
      </Finding>

      <Finding title="Weighting sites by quality made no consistent difference">
        <p>
          This was the project&apos;s main idea: give more say to sites whose models do well. Across {q.pairs} matched pairs of
          runs it beat the standard method in {q.qualityHigherIn}, and the average difference
          was {q.meanDifference >= 0 ? '+' : ''}{q.meanDifference.toFixed(4)}. In these tests it neither helped nor hurt in any
          way we could rely on.
        </p>
      </Finding>

      {alone && (
        <Finding title="Sharing helped most sites, but not every one" chart={<SiteChart data={alone} />}>
          <p>
            We also trained each site alone, with no sharing, and repeated it {runs} times. The global model beat{' '}
            {beaten} of the 5 sites every time.{better.length > 0 && ` It lost to ${better.join(' and ')} every time.`}
          </p>
          <p>This is one way of splitting the data. Another split could favour a different site.</p>
        </Finding>
      )}

      {alone && (
        <Finding title="A second check caught most of what was missed">
          <p>
            A different kind of model, a random forest also trained without sharing traffic, re-checked the global
            model&apos;s work. It found {pct(second.shareOfMissesFound.mean)} of the missed attacks, and{' '}
            {pct(second.shareOfFlagsRight.mean)} of the connections it pointed out really were attacks.
          </p>
          <p>
            Working alone it caught {pct(alone.checkerAlone.caught.mean)} of attacks with {pct(alone.checkerAlone.falseAlarms.mean)}{' '}
            false alarms, better than the global model&apos;s {pct(alone.models.global.caught.mean)} and{' '}
            {pct(alone.models.global.falseAlarms.mean)}. For this data, the forest was the better detector.
          </p>
        </Finding>
      )}

      <Finding title="The more the sites differ, the harder it gets" chart={<SplitChart rows={data.heterogeneity} />}>
        <p>
          When each site sees very different traffic, the shared model scores lower. How much lower depends on the luck of
          the split: from {Math.min(...range).toFixed(2)} to {Math.max(...range).toFixed(2)} across three very uneven ones.
        </p>
      </Finding>

      <Finding title="What it still gets wrong">
        <ul className="space-y-3">
          {data.rareClasses.map((c) => (
            <li key={c.class} className="border-t border-line pt-3">
              <span className="font-medium text-white">{ATTACKS[c.class].name}</span>: scored {c.f1Smote.toFixed(2)} even with SMOTE
              ({c.f1NoBalancing.toFixed(2)} without), on only {c.testRows} test connections.
            </li>
          ))}
          <li className="border-t border-line pt-3">
            {data.absentClasses.map((c) => ATTACKS[c].name).join(', ')} never appear in the test traffic, so nothing here says whether it can catch them.
          </li>
          <li className="border-t border-line pt-3">
            Each run used 5% of the training data for 10 rounds, on one dataset from 2017. A real network would need its own testing.
          </li>
        </ul>
        <p className="pt-4 text-sm text-faint">Numbers from {data.source}. The full notes are in NOTES.md in that folder.</p>
      </Finding>
    </div>
  );
}
