import { AlertCircle } from 'lucide-react';

export default function ErrorMessage({ message, onRetry }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-16">
      <AlertCircle className="text-accent-red" size={32} />
      <p className="text-sm text-gray-400">{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="rounded border border-surface-border bg-surface-raised px-4 py-2 text-sm text-gray-300 transition-colors hover:border-accent/50 hover:text-white"
        >
          Retry
        </button>
      )}
    </div>
  );
}
