import { useState } from 'react';
import { Outlet } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import Sidebar from './Sidebar';
import { USE_MOCK } from '../../services/api';

export default function Layout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="min-h-screen bg-surface">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      {sidebarOpen && (
        <div
          className="fixed inset-0 z-20 bg-black/50 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <main className="min-h-screen lg:ml-64">
        <div className="sticky top-0 z-10 flex items-center border-b border-surface-border bg-surface px-4 py-3 lg:hidden">
          <button
            onClick={() => setSidebarOpen(true)}
            className="rounded p-2 text-gray-400 hover:bg-surface-raised hover:text-white"
          >
            <Menu size={20} />
          </button>
          <span className="ml-3 text-sm font-semibold text-white">FedIDS</span>
        </div>
        {USE_MOCK && (
          <div className="border-b border-accent-amber/30 bg-accent-amber/10 px-4 py-2 text-center text-xs text-accent-amber">
            Mock mode (VITE_USE_MOCK=true): development fixtures, not experimental results.
          </div>
        )}
        <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
