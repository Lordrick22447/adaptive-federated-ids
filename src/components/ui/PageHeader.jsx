import DemoBadge from './DemoBadge';

export default function PageHeader({ title, subtitle, badge }) {
  return (
    <div className="mb-8 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-gray-400">{subtitle}</p>}
      </div>
      {badge && <DemoBadge label={badge} />}
    </div>
  );
}
