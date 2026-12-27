import { AlertTriangle } from 'lucide-react';

export function Failed({ message, retry }) {
  return (
    <div role="alert" className="panel flex flex-wrap items-center gap-4 border-amber/50 p-5">
      <AlertTriangle className="h-5 w-5 shrink-0 text-amber" />
      <p className="flex-1">{message}</p>
      {retry && <button type="button" className="btn-quiet" onClick={retry}>Try again</button>}
    </div>
  );
}

export function Loading({ children = 'Loading…', className = 'h-64' }) {
  return <div role="status" className={`panel flex animate-pulse items-center justify-center text-dim ${className}`}>{children}</div>;
}
