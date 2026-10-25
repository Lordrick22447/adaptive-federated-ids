import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Network,
  Users,
  Brain,
  ShieldAlert,
  Database,
  FlaskConical,
  Info,
  Shield,
  X,
} from 'lucide-react';

const navItems = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/federated-network', label: 'Federated Network', icon: Network },
  { to: '/client-analysis', label: 'Client Analysis', icon: Users },
  { to: '/global-model', label: 'Global Model', icon: Brain },
  { to: '/intrusion-detection', label: 'Intrusion Detection', icon: ShieldAlert },
  { to: '/dataset', label: 'Dataset', icon: Database },
  { to: '/experiments', label: 'Experiments', icon: FlaskConical },
  { to: '/system-info', label: 'System Information', icon: Info },
];

export default function Sidebar({ open = false, onClose }) {
  return (
    <aside
      className={`fixed inset-y-0 left-0 z-30 flex w-64 flex-col border-r border-surface-border bg-surface-raised transition-transform duration-200 lg:translate-x-0 ${
        open ? 'translate-x-0' : '-translate-x-full'
      }`}
    >
      <div className="flex items-center justify-between border-b border-surface-border px-5 py-5">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-accent/10 text-accent">
            <Shield size={20} />
          </div>
          <div>
            <p className="text-sm font-semibold text-white">FedIDS</p>
            <p className="text-[10px] text-gray-500">Research Prototype</p>
          </div>
        </div>
        <button
          onClick={onClose}
          className="rounded p-1 text-gray-500 hover:text-white lg:hidden"
        >
          <X size={18} />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4">
        <ul className="space-y-0.5">
          {navItems.map(({ to, label, icon: Icon }) => (
            <li key={to}>
              <NavLink
                to={to}
                end={to === '/'}
                onClick={onClose}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-md px-3 py-2.5 text-sm transition-colors ${
                    isActive
                      ? 'bg-accent/10 font-medium text-accent'
                      : 'text-gray-400 hover:bg-surface-card hover:text-gray-200'
                  }`
                }
              >
                <Icon size={18} />
                {label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      <div className="border-t border-surface-border px-5 py-4">
        <p className="text-[10px] leading-relaxed text-gray-600">
          B.Tech Final Year Project — Adaptive Quality-Aware Federated Learning for Cyber Attack Detection
        </p>
      </div>
    </aside>
  );
}
