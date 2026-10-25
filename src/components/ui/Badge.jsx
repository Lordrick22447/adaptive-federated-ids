const variants = {
  online: 'bg-accent-green/10 text-accent-green border-accent-green/30',
  offline: 'bg-gray-500/10 text-gray-400 border-gray-500/30',
  training: 'bg-accent-amber/10 text-accent-amber border-accent-amber/30',
  ready: 'bg-accent-green/10 text-accent-green border-accent-amber/30',
  demo: 'bg-accent-cyan/10 text-accent-cyan border-accent-cyan/30',
  prototype: 'bg-accent/10 text-accent border-accent/30',
  attack: 'bg-accent-red/10 text-accent-red border-accent-red/30',
  benign: 'bg-accent-green/10 text-accent-green border-accent-green/30',
  default: 'bg-surface-raised text-gray-300 border-surface-border',
};

export default function Badge({ children, variant = 'default', className = '' }) {
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium ${variants[variant] || variants.default} ${className}`}
    >
      {children}
    </span>
  );
}
