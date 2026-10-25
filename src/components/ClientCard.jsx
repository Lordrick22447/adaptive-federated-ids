import { Server, Monitor, Wifi } from 'lucide-react';
import { Badge } from './ui';
import { count, fixed, text } from '../utils/format';

export default function ClientStatusCard({ client }) {
  return (
    <div className="rounded-lg border border-surface-border bg-surface-raised p-4">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Monitor size={16} className="text-accent" />
          <span className="text-sm font-medium text-white">{client.name}</span>
        </div>
        <Badge variant="prototype">simulated</Badge>
      </div>
      <dl className="space-y-2 text-xs">
        <div className="flex justify-between gap-2">
          <dt className="text-gray-500">Data Profile</dt>
          <dd className="text-right text-gray-300">{text(client.dataProfile)}</dd>
        </div>
        <div className="flex justify-between">
          <dt className="text-gray-500">Local Samples</dt>
          <dd className="font-mono text-gray-300">{count(client.localSamples)}</dd>
        </div>
        <div className="flex justify-between">
          <dt className="text-gray-500">Quality-aware Weight</dt>
          <dd className="font-mono text-gray-300">{fixed(client.qualityAwareWeight, 3)}</dd>
        </div>
      </dl>
    </div>
  );
}

export function NetworkNode({ type, label, data, isCenter = false }) {
  const Icon = isCenter ? Server : Monitor;

  return (
    <div
      className={`relative flex min-w-0 flex-col items-center break-words rounded-lg border p-3 ${
        isCenter
          ? 'border-accent/40 bg-accent/5'
          : 'border-surface-border bg-surface-card'
      }`}
    >
      <div className={`mb-2 rounded-lg p-2.5 ${isCenter ? 'bg-accent/20 text-accent' : 'bg-surface-raised text-gray-400'}`}>
        <Icon size={isCenter ? 28 : 20} />
      </div>
      <p className={`text-sm font-semibold ${isCenter ? 'text-accent' : 'text-white'}`}>{label}</p>
      {data && (
        <div className="mt-3 w-full space-y-1.5 text-[11px]">
          {data.status && (
            <div className="flex items-center justify-between">
              <span className="text-gray-500">Status</span>
              <Badge variant={data.status}>{data.status}</Badge>
            </div>
          )}
          {data.dataProfile && (
            <div className="flex flex-col">
              <span className="text-gray-500">Distribution</span>
              <span className="min-w-0 text-gray-300">{data.dataProfile}</span>
            </div>
          )}
          {typeof data.localSamples === 'number' && (
            <div className="flex justify-between">
              <span className="text-gray-500">Samples</span>
              <span className="font-mono text-gray-300">{count(data.localSamples)}</span>
            </div>
          )}
          {data.modelStatus && (
            <div className="flex justify-between">
              <span className="text-gray-500">Model</span>
              <span className="text-gray-300">{data.modelStatus}</span>
            </div>
          )}
          {data.lastUpdate && (
            <div className="flex justify-between">
              <span className="text-gray-500">Last Update</span>
              <span className="text-gray-400">{data.lastUpdate}</span>
            </div>
          )}
          {typeof data.qualityAwareWeight === 'number' && (
            <div className="flex justify-between">
              <span className="text-gray-500">QA Weight</span>
              <span className="font-mono text-accent-green">{fixed(data.qualityAwareWeight, 3)}</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export function ConnectionLine({ className = '' }) {
  return (
    <div className={`relative ${className}`}>
      <svg className="h-full w-full" preserveAspectRatio="none">
        <line
          x1="50%"
          y1="0%"
          x2="50%"
          y2="100%"
          stroke="#3b82f6"
          strokeWidth="1"
          strokeDasharray="4 4"
          className="animate-pulse-slow opacity-40"
        />
      </svg>
      <Wifi size={12} className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 text-accent/60" />
    </div>
  );
}
