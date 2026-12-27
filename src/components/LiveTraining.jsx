import { Check, LoaderCircle } from 'lucide-react';
import { useEffect, useState } from 'react';
import { getLiveTraining, getLiveTrainingRun, startLiveTraining } from '../lib/api';
import { pct } from '../lib/format';
import { Failed } from './Status';

/** Starts a genuine short Flower training run on this computer and follows it. */
export default function LiveTraining() {
  const [run, setRun] = useState(null);
  const [error, setError] = useState(null);
  const [starting, setStarting] = useState(false);
  const running = run?.state === 'running';

  useEffect(() => {
    getLiveTraining().then((d) => setRun(d.run), (e) => setError(e.message));
  }, []);
  useEffect(() => {
    if (!running) return undefined;
    const timer = setInterval(() => getLiveTrainingRun(run.runId).then(setRun, (e) => setError(e.message)), 1500);
    return () => clearInterval(timer);
  }, [running, run?.runId]);

  const start = async () => {
    setStarting(true);
    setError(null);
    try {
      setRun(await startLiveTraining('quality_aware'));
    } catch (e) {
      setError(e.message);
    } finally {
      setStarting(false);
    }
  };
  const done = run ? run.rounds.filter((r) => r.round > 0) : [];
  return (
    <section className="panel grid gap-8 p-6 sm:p-8 lg:grid-cols-2">
      <div>
        <h2 className="text-3xl">Train one for real</h2>
        <p className="mt-3 text-dim">
          Start five simulated sites on this computer and train a new model from nothing, in three quick rounds on 1% of
          the data. It takes about a minute. Being this short, it will score well below the finished model.
        </p>
        <button type="button" className="btn-primary mt-6" onClick={start} disabled={running || starting}>
          {(running || starting) && <LoaderCircle className="h-4 w-4 animate-spin" />}
          {running || starting ? 'Training…' : run ? 'Train again' : 'Start training'}
        </button>
      </div>
      <div aria-live="polite">
        {error && <Failed message={error} />}
        {!run && !error && <p className="text-dim">Each round&apos;s real score will appear here as it finishes.</p>}
        {run && (
          <>
            <ol className="space-y-3">
              {[1, 2, 3].slice(0, run.totalRounds).map((n) => {
                const r = done.find((d) => d.round === n);
                return (
                  <li key={n} className="num flex min-h-[3.5rem] items-center gap-4 border-b border-line">
                    {r ? <Check className="h-5 w-5 text-ok" /> : <span className={`h-5 w-5 rounded-full border-2 border-line ${running && n === done.length + 1 ? 'animate-pulse border-ember' : ''}`} />}
                    <span className="flex-1 whitespace-nowrap font-medium">Round {n}</span>
                    <span className="text-right text-dim">{r ? `${pct(r.accuracy)} correct, macro-F1 ${r.macroF1.toFixed(3)}` : running && n === done.length + 1 ? 'Working…' : ''}</span>
                  </li>
                );
              })}
            </ol>
            <p className="mt-4 text-sm text-faint">
              {running && (done.length ? `Running for ${Math.round(run.elapsedSeconds)} seconds.` : `Starting the five sites, ${Math.round(run.elapsedSeconds)} seconds so far.`)}
              {run.state === 'completed' && `Finished. Saved in f1/${run.runFolder?.replaceAll('\\', '/') ?? 'runs/live'}.`}
              {run.state === 'failed' && `Training stopped: ${run.error?.message}`}
            </p>
          </>
        )}
      </div>
    </section>
  );
}
