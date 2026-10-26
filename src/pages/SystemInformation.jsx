import { Card, PageHeader } from '../components/ui';

const techStack = [
  'Python', 'PyTorch', 'Pandas', 'NumPy', 'Scikit-learn',
  'Matplotlib', 'Jupyter', 'FastAPI', 'React',
];

const domains = [
  'Artificial Intelligence',
  'Cybersecurity',
  'Federated Learning',
  'Network Intrusion Detection',
];

const researchFocus = [
  'Non-IID client data distribution',
  'Quality-aware aggregation (vs. FedAvg)',
  'Repeatability across random seeds',
  'Privacy-preserving collaborative learning',
];

export default function SystemInformation() {
  return (
    <div>
      <PageHeader
        title="System Information"
        subtitle="Project metadata and technology stack"
      />

      <div className="mb-8 rounded-lg border border-surface-border bg-surface-card px-6 py-5">
        <h2 className="text-lg font-semibold text-white">
          Adaptive Quality-Aware Federated Learning for Privacy-Preserving Cyber Attack Detection under Non-IID Data Distribution
        </h2>
        <p className="mt-2 text-sm text-gray-400">
          B.Tech Computer Science — Final Year Research Project
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Technology Stack">
          <div className="flex flex-wrap gap-2">
            {techStack.map((tech) => (
              <span
                key={tech}
                className="rounded border border-surface-border bg-surface-raised px-3 py-1.5 text-sm text-gray-300"
              >
                {tech}
              </span>
            ))}
          </div>
          <div className="mt-4 border-t border-surface-border pt-4">
            <dl className="space-y-2 text-sm">
              <div className="flex justify-between">
                <dt className="text-gray-500">Frontend</dt>
                <dd className="text-gray-300">React + Vite + Tailwind CSS</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Backend</dt>
                <dd className="text-gray-300">FastAPI (saved artifacts)</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Flower</dt>
                <dd
                  className="cursor-help text-gray-300"
                  title="Flower simulations run separately; saved experiment results are displayed through the backend API."
                >
                  Integrated (simulation)
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Visualization</dt>
                <dd className="text-gray-300">Recharts</dd>
              </div>
            </dl>
          </div>
        </Card>

        <Card title="Dataset">
          <div className="space-y-4">
            <div>
              <p className="text-2xl font-semibold text-white">CICIDS2017</p>
              <p className="mt-1 text-sm text-gray-400">Canadian Institute for Cybersecurity</p>
            </div>
            <p className="text-sm leading-relaxed text-gray-400">
              A comprehensive intrusion detection dataset containing labeled network flow records
              captured over five days, including benign traffic and various attack types such as
              DDoS, PortScan, Bot, Brute Force, and Web Attacks.
            </p>
          </div>
        </Card>

        <Card title="Project Domain">
          <div className="flex flex-wrap gap-2">
            {domains.map((domain) => (
              <span
                key={domain}
                className="rounded border border-accent/20 bg-accent/5 px-3 py-1.5 text-sm text-accent"
              >
                {domain}
              </span>
            ))}
          </div>
        </Card>

        <Card title="Research Focus">
          <ul className="space-y-3">
            {researchFocus.map((item) => (
              <li key={item} className="flex items-start gap-3 text-sm text-gray-300">
                <span className="mt-1.5 h-1.5 w-1.5 flex-shrink-0 rounded-full bg-accent" />
                {item}
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card title="Architecture Overview" className="mt-6">
        <div className="grid gap-4 text-sm md:grid-cols-3">
          <div className="rounded border border-surface-border bg-surface-raised p-4">
            <p className="font-medium text-white">Data Layer</p>
            <p className="mt-2 text-xs leading-relaxed text-gray-400">
              CICIDS2017 preprocessed into non-IID client partitions with class imbalance representing realistic federated scenarios.
            </p>
          </div>
          <div className="rounded border border-surface-border bg-surface-raised p-4">
            <p className="font-medium text-white">Federated Layer</p>
            <p className="mt-2 text-xs leading-relaxed text-gray-400">
              Five simulated clients trained with FedAvg and quality-aware aggregation. Flower: Integrated (simulation). Flower simulations run separately; saved results are served through the backend API.
            </p>
          </div>
          <div className="rounded border border-surface-border bg-surface-raised p-4">
            <p className="font-medium text-white">Presentation Layer</p>
            <p className="mt-2 text-xs leading-relaxed text-gray-400">
              This React dashboard reads saved experiment results from the FastAPI backend to visualise client partitions, aggregation weights, and evaluation metrics.
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
}
