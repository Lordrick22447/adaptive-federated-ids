export default function StatCard({ label, value, suffix = '', icon: Icon, trend, variant = 'default' }) {
  const variants = {
    default: 'border-surface-border',
    accent: 'border-accent/30',
    success: 'border-accent-green/30',
    warning: 'border-accent-amber/30',
  };

  const iconColors = {
    default: 'text-accent',
    accent: 'text-accent',
    success: 'text-accent-green',
    warning: 'text-accent-amber',
  };

  return (
    <div className={`card flex flex-col gap-3 border ${variants[variant]}`}>
      <div className="flex items-center justify-between">
        <span className="section-title">{label}</span>
        {Icon && (
          <div className={`rounded-md bg-surface-raised p-2 ${iconColors[variant]}`}>
            <Icon size={16} />
          </div>
        )}
      </div>
      <div>
        <span className="stat-value">
          {value}
          {suffix && <span className="ml-0.5 text-lg text-gray-400">{suffix}</span>}
        </span>
        {trend && <p className="mt-1 text-xs text-gray-500">{trend}</p>}
      </div>
    </div>
  );
}
