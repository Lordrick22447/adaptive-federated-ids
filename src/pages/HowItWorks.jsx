import DecisionScene from '../components/DecisionScene';
import LearningScene from '../components/LearningScene';
import LiveTraining from '../components/LiveTraining';
import { Failed, Loading } from '../components/Status';
import { useApi } from '../hooks/useApi';
import { getTrainingReplay } from '../lib/api';

export default function HowItWorks() {
  const { data, error, loading, retry } = useApi(getTrainingReplay);
  return (
    <div className="page pt-12">
      <h1 className="text-4xl sm:text-5xl">How it works</h1>
      <p className="mt-4 max-w-2xl text-lg text-dim">
        Two things happen here. Five sites train one model together, then that model judges each connection.
      </p>

      <section className="mt-14" aria-labelledby="learn">
        <h2 id="learn" className="text-3xl">Learning together</h2>
        <p className="mb-6 mt-3 max-w-2xl text-dim">
          This replays a training run we saved. The scores, sizes and shares are from that run. The five sites are
          simulated by splitting one public dataset unevenly.
        </p>
        {loading && <Loading className="h-[34rem]" />}
        {error && <Failed message={error} retry={retry} />}
        {data && <LearningScene replay={data} />}
      </section>

      <section className="mt-24" aria-labelledby="decide">
        <h2 id="decide" className="text-3xl">Judging one connection</h2>
        <p className="mb-6 mt-3 max-w-2xl text-dim">
          Pick some recorded traffic and follow it through the trained model. These are its real inner values.
        </p>
        <DecisionScene />
      </section>

      <div className="mt-24"><LiveTraining /></div>
    </div>
  );
}
