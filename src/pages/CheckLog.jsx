import { Download, FileUp } from 'lucide-react';
import { useRef, useState } from 'react';
import { Failed, Loading } from '../components/Status';
import { useApi } from '../hooks/useApi';
import { checkLog, getSampleLog, getServers } from '../lib/api';
import { ATTACKS, BENIGN, label } from '../lib/attacks';
import { bytes, count, duration, pct } from '../lib/format';
import webLog from '../../sample_logs/log_1_web_server_attack.csv?url';
import breakInLog from '../../sample_logs/log_2_break_in_attempt.csv?url';

const EXAMPLES = [
  { file: 'log_1_web_server_attack.csv', url: webLog, title: 'Log 1: web server attack', what: 'Someone is trying to knock a website offline.' },
  { file: 'log_2_break_in_attempt.csv', url: breakInLog, title: 'Log 2: break-in attempt', what: 'Someone is looking for a way in and guessing passwords.' },
];

async function readExample(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error('The example log could not be opened.');
  return response.text();
}

const nameOf = (id) => (id === 'global' ? 'Global model' : `Site ${id.split('-')[1]}`);
const plural = (n, one, many) => `${count(n)} ${n === 1 ? one : many}`;

const KINDS = {
  agreed: { title: 'Both agree', what: 'Both checks call these attacks. Deal with them first.' },
  'possible-miss': { title: 'Possible misses', what: 'The server let these through. The second check says attack.' },
  doubtful: { title: 'Doubtful alerts', what: 'The server raised an alert. The second check says normal.' },
};

function ServerPicker({ servers, value, onChange }) {
  return (
    <fieldset>
      <legend className="font-display text-xl font-bold">1. Choose who checks it</legend>
      <p className="mt-1 max-w-2xl text-dim">
        Each site's model learned only from that site's traffic. The global model was trained by all five together.
      </p>
      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {servers.map((s) => (
          <label key={s.id} className={`cursor-pointer rounded-xl border p-4 focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-ember ${value === s.id ? 'border-ember bg-raised' : 'border-line bg-panel hover:border-white/50'}`}>
            <span className="flex items-center gap-3">
              <input type="radio" name="server" value={s.id} checked={value === s.id} onChange={() => onChange(s.id)} className="h-4 w-4 accent-[#ff5a1f] focus-visible:outline-none" />
              <span className="font-display text-lg font-bold">{nameOf(s.id)}</span>
            </span>
            <span className="num mt-2 block text-sm text-dim">
              Catches {pct(s.attacksFlagged / s.attacks)} of attacks, with false alarms on {pct(s.falseAlarms / s.benign)} of normal traffic.
            </span>
            <span className="num mt-1 block text-sm text-faint">
              Weakest on {label(s.weakest.name)}: {s.weakest.flagged} of {s.weakest.flows} caught.
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function Drop({ busy, onRun }) {
  const input = useRef(null);
  const [over, setOver] = useState(false);
  const pick = (file) => file && onRun(file.name, () => file.text());
  return (
    <section aria-labelledby="log-step">
      <h2 id="log-step" className="text-xl">2. Give it a log</h2>
      <div
        className={`panel mt-4 flex flex-col gap-5 border-dashed p-6 md:flex-row md:items-center ${over ? 'border-ember bg-raised' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); if (!busy) pick(e.dataTransfer.files[0]); }}
      >
        <FileUp className="h-8 w-8 shrink-0 text-ember" aria-hidden="true" />
        <p className="flex-1 text-dim">
          <span className="font-semibold text-white">Drop a connection log here.</span> It must be a CSV from
          CICFlowMeter with the CICIDS2017 column names. It is checked on this computer and not saved.
        </p>
        <div className="flex flex-wrap gap-3">
          <button type="button" className="btn-primary" disabled={busy} onClick={() => input.current.click()}>Choose a log</button>
          <button type="button" className="btn-quiet" disabled={busy} onClick={() => onRun('Sample log', getSampleLog)}>Try the sample log</button>
        </div>
        <input ref={input} type="file" accept=".csv,text/csv" className="hidden" aria-label="Log file" onChange={(e) => { pick(e.target.files[0]); e.target.value = ''; }} />
      </div>
      <h3 className="mt-6 text-lg">Or use one of these</h3>
      <ul className="mt-3 grid gap-3 md:grid-cols-2">
        {EXAMPLES.map((x) => (
          <li key={x.file} className="panel flex flex-col gap-4 p-5">
            <div className="flex-1">
              <p className="font-semibold">{x.title}</p>
              <p className="mt-1 text-sm text-dim">{x.what}</p>
            </div>
            <div className="flex flex-wrap gap-3">
              <button type="button" className="btn-quiet" disabled={busy} onClick={() => onRun(x.file, () => readExample(x.url))} aria-label={`Check ${x.title}`}>Check this log</button>
              <a className="inline-flex min-h-[44px] items-center gap-2 px-3 font-medium text-dim hover:text-white" href={x.url} download={x.file} aria-label={`Download ${x.title}`}>
                <Download className="h-4 w-4" aria-hidden="true" /> Download
              </a>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Says({ verdict }) {
  return <span className={verdict === BENIGN ? 'text-dim' : 'font-semibold text-white'}>{label(verdict)}</span>;
}

function Findings({ result, limit }) {
  const [kind, setKind] = useState('agreed');
  const rows = result.findings.filter((f) => f.kind === kind);
  const total = result.counts[kind];
  const head = ['Row', 'Server says', 'Second check says', ...(result.truth ? ['Really was'] : []), 'Port', 'Lasted', 'Data'];
  return (
    <section className="panel overflow-hidden" aria-label="Findings">
      <div role="group" aria-label="Which findings to show" className="grid border-b border-line md:grid-cols-3">
        {Object.entries(KINDS).map(([k, v]) => (
          <button key={k} type="button" aria-pressed={kind === k} onClick={() => setKind(k)}
            className={`border-b-2 p-5 text-left ${kind === k ? 'border-ember bg-raised' : 'border-transparent hover:bg-raised/50'}`}>
            <span className="num font-display text-3xl font-bold">{count(result.counts[k])}</span>
            <span className="mt-1 block font-semibold">{v.title}</span>
            <span className="mt-1 block text-sm text-dim">{v.what}</span>
          </button>
        ))}
      </div>
      {!rows.length ? <p className="p-5 text-dim">None in this log.</p> : (
        <div className="max-h-[28rem] overflow-auto" tabIndex={0} role="region" aria-label={KINDS[kind].title}>
          <table className="w-full min-w-[42rem] text-left text-sm">
            <thead className="sticky top-0 bg-panel text-faint"><tr>{head.map((h) => <th key={h} className="border-b border-line px-5 py-3 font-medium">{h}</th>)}</tr></thead>
            <tbody>
              {rows.map((f) => (
                <tr key={f.id} className="num border-b border-line/60">
                  <td className="px-5 py-2.5 text-faint">{f.line}</td>
                  <td className="px-5 py-2.5"><Says verdict={f.verdict} /> <span className="text-faint">{pct(f.confidence, 0)} sure</span></td>
                  <td className="px-5 py-2.5"><Says verdict={f.second} /></td>
                  {result.truth && <td className="px-5 py-2.5"><Says verdict={f.actual} /></td>}
                  <td className="px-5 py-2.5">{f.port}{f.service && <span className="text-faint"> {f.service}</span>}</td>
                  <td className="px-5 py-2.5">{duration(f.durationMs)}</td>
                  <td className="px-5 py-2.5">{bytes(f.bytes)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {total > limit && <p className="border-t border-line px-5 py-3 text-sm text-faint">Showing {limit} of {count(total)}. The counts cover every row.</p>}
    </section>
  );
}

function Compare({ servers, value, onChange }) {
  const truth = servers[value].truth;
  const head = ['Checked by', 'Alerts', ...(truth ? ['Attacks caught', 'False alarms'] : []), 'Possible misses', 'Doubtful alerts'];
  return (
    <section>
      <h2 className="text-2xl">The same log on every server</h2>
      <div className="panel mt-4 overflow-x-auto" tabIndex={0} role="region" aria-label="Comparison of servers">
        <table className="num w-full min-w-[40rem] text-left">
          <thead className="text-sm text-faint"><tr>{head.map((h) => <th key={h} className="border-b border-line px-5 py-3 font-medium">{h}</th>)}</tr></thead>
          <tbody>
            {Object.entries(servers).map(([id, r]) => (
              <tr key={id} className={`border-b border-line/60 last:border-0 ${id === value ? 'bg-raised' : ''}`}>
                <th scope="row" className="px-5 font-semibold">
                  <button type="button" className="min-h-[44px] underline decoration-white/30 underline-offset-4 hover:decoration-ember" onClick={() => onChange(id)}>{nameOf(id)}</button>
                </th>
                <td className="px-5">{count(r.flagged)}</td>
                {truth && <><td className="px-5">{count(r.truth.found)} of {count(r.truth.attacks)}</td><td className="px-5">{count(r.truth.falseAlarms)}</td></>}
                <td className="px-5">{count(r.counts['possible-miss'])}</td>
                <td className="px-5">{count(r.counts.doubtful)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Report({ name, result, server, onServer }) {
  const r = result.servers[server];
  const t = r.truth;
  const who = server === 'global' ? 'The global model' : nameOf(server);
  const misses = r.counts['possible-miss'];
  const types = Object.entries(r.types).sort((a, b) => b[1] - a[1]);
  return (
    <div className="space-y-8" aria-live="polite">
      <section>
        <h2 className="max-w-3xl text-3xl">
          {r.flagged ? `${who} found ${plural(r.flagged, 'suspicious connection', 'suspicious connections')}.` : `${who} found nothing suspicious.`}{' '}
          {misses ? `The second check flagged ${count(misses)} more.` : 'The second check flagged nothing more.'}
        </h2>
        <p className="mt-3 max-w-3xl text-dim">
          {name}: {plural(result.flows, 'connection', 'connections')}, every one read by both checks.
          {result.skipped > 0 && ` ${plural(result.skipped, 'row was', 'rows were')} not checked because of missing or unreadable values.`}
          {result.truncated && ` The log is longer than that: only the first ${count(result.flows)} rows were checked.`}
        </p>
      </section>

      {types.length > 0 && (
        <section>
          <h2 className="text-2xl">What it detected</h2>
          <ul className="mt-4 grid gap-x-10 lg:grid-cols-2">
            {types.map(([k, n]) => (
              <li key={k} className="grid grid-cols-[4rem_1fr] gap-4 border-t border-line py-4">
                <span className="num font-display text-3xl font-bold text-ember">{count(n)}</span>
                <div>
                  <h3 className="text-lg">{label(k)}</h3>
                  <p className="mt-1 text-sm text-dim">{ATTACKS[k].what}</p>
                  <p className="mt-1 text-sm text-dim"><span className="font-semibold text-white">What to do:</span> {ATTACKS[k].action}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      <Findings key={server} result={r} limit={result.listLimit} />

      {t && (
        <section className="panel p-5 sm:p-7">
          <h2 className="text-2xl">Was anything left out?</h2>
          <p className="mt-2 max-w-3xl text-dim">
            This log says what each connection really was, so we can mark the result. The models never see those answers.
          </p>
          <dl className="mt-5 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {[
              [`${count(t.found)} of ${count(t.attacks)}`, `attacks caught by ${server === 'global' ? 'the global model' : nameOf(server)}`],
              [count(t.recovered), 'more caught by the second check'],
              [count(t.missedByBoth), 'missed by both'],
              [`${count(t.doubtedFalseAlarms)} of ${count(t.falseAlarms)}`, 'false alarms the second check doubted'],
            ].map(([v, k]) => <div key={k} className="flex flex-col-reverse justify-end"><dt className="text-dim">{k}</dt><dd className="num font-display text-3xl font-bold">{v}</dd></div>)}
          </dl>
        </section>
      )}

      <Compare servers={result.servers} value={server} onChange={onServer} />
    </div>
  );
}

export default function CheckLog() {
  const { data, error, loading, retry } = useApi(getServers);
  const [server, setServer] = useState('global');
  const [state, setState] = useState({ status: 'idle' });
  const run = async (name, read) => {
    setState({ status: 'checking', name });
    try {
      setState({ status: 'done', name, result: await checkLog(await read()) });
    } catch (e) {
      setState({ status: 'failed', message: e.message });
    }
  };
  const g = data?.servers.find((s) => s.id === 'global');

  return (
    <div className="page pt-10">
      <h1 className="text-4xl sm:text-5xl">Check a log</h1>
      <p className="mt-3 max-w-3xl text-dim">
        One server&apos;s model looks for attacks in your log. Then a second, different model reads every row again to see
        what the first one missed.
      </p>
      {loading && <Loading className="mt-8 h-72" />}
      {error && <div className="mt-8"><Failed message={error} retry={retry} /></div>}
      {data && (
        <div className="mt-10 space-y-12">
          <ServerPicker servers={data.servers} value={server} onChange={setServer} />
          <Drop busy={state.status === 'checking'} onRun={run} />
          {state.status === 'checking' && <Loading className="h-40">Checking {state.name} twice…</Loading>}
          {state.status === 'failed' && <Failed message={state.message} />}
          {state.status === 'done' && <Report name={state.name} result={state.result} server={server} onServer={setServer} />}
          <section className="max-w-3xl border-t border-line pt-6 text-sm text-dim">
            <h2 className="text-lg text-white">How the second check works</h2>
            <p className="mt-2">
              It is a random forest: many small decision trees, a different method from the neural networks above. Each
              site grew its own trees and only the trees were shared. On {count(data.testRows)} test connections it
              pointed out {count(g.secondCheck.possibleMisses)} the global model had let through,
              and {count(g.secondCheck.realMisses)} of those really were attacks. Working
              alone, it catches {pct(data.checkerAlone.attacksFlagged / data.checkerAlone.attacks)} of attacks, which is more than any of the
              neural networks except Site 4, and it raises far fewer false alarms than all of them. It can be wrong too, so an attack both
              models miss will not show up here.
            </p>
          </section>
        </div>
      )}
    </div>
  );
}
