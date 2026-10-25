import { FlaskConical } from 'lucide-react';

export default function DemoBadge({ label = 'Prototype / Demo' }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded border border-accent-cyan/30 bg-accent-cyan/10 px-2.5 py-1 text-xs font-medium text-accent-cyan">
      <FlaskConical size={12} />
      {label}
    </span>
  );
}
