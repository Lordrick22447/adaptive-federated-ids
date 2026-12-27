import { Check, CircleAlert, ShieldAlert, TriangleAlert } from 'lucide-react';
import { label } from '../lib/attacks';

export const OUTCOMES = {
  caught: { text: 'Attack caught', tone: 'text-ember', Icon: ShieldAlert },
  flagged: { text: 'Flagged as attack', tone: 'text-ember', Icon: ShieldAlert },
  missed: { text: 'Attack missed', tone: 'text-amber', Icon: TriangleAlert },
  'false-alarm': { text: 'False alarm', tone: 'text-amber', Icon: CircleAlert },
  normal: { text: 'Normal', tone: 'text-faint', Icon: Check },
};

/** One flow's verdict: icon and words always travel together, never colour alone. */
export default function Verdict({ flow, className = '' }) {
  const { text, tone, Icon } = OUTCOMES[flow.outcome];
  const detail = flow.outcome === 'normal' ? null
    : flow.outcome === 'missed' ? label(flow.actual)
      : label(flow.verdict);
  return (
    <span className={`flex min-w-0 items-center gap-2 ${className}`}>
      <Icon className={`h-4 w-4 shrink-0 ${tone}`} aria-hidden="true" />
      <span className="truncate">
        {detail ? <><span className="font-semibold text-white">{detail}</span><span className="text-dim"> · {text.toLowerCase()}</span></> : <span className="text-dim">{text}</span>}
      </span>
    </span>
  );
}
