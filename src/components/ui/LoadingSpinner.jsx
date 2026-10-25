export default function LoadingSpinner({ message = 'Loading...' }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-16">
      <div className="h-8 w-8 animate-spin rounded-full border-2 border-surface-border border-t-accent" />
      <p className="text-sm text-gray-500">{message}</p>
    </div>
  );
}
