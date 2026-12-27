import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { Menu, X } from 'lucide-react';

const LINKS = [
  { to: '/detect', label: 'Live detection' },
  { to: '/check-log', label: 'Check a log' },
  { to: '/how-it-works', label: 'How it works' },
  { to: '/results', label: 'Results' },
];

function Logo() {
  return (
    <Link to="/" className="flex min-h-[44px] items-center gap-2.5" aria-label="FedIDS home">
      <img src="/shield.svg" alt="" className="h-9 w-9" />
      <span className="font-display text-xl font-extrabold tracking-tight">FedIDS</span>
    </Link>
  );
}

export default function Layout() {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  useEffect(() => {
    setOpen(false);
    window.scrollTo(0, 0);
  }, [pathname]);

  const linkClass = ({ isActive }) =>
    `flex min-h-[44px] items-center border-b-2 font-medium transition-colors ${
      isActive ? 'border-ember text-white' : 'border-transparent text-dim hover:text-white'
    }`;

  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded focus:bg-brand focus:px-4 focus:py-2">
        Skip to content
      </a>
      <header className="sticky top-0 z-40 border-b border-white/10 bg-ink/95 backdrop-blur">
        <div className="page flex h-16 items-center justify-between">
          <Logo />
          <nav className="hidden items-center gap-8 md:flex" aria-label="Main">
            {LINKS.map((l) => <NavLink key={l.to} to={l.to} className={linkClass}>{l.label}</NavLink>)}
          </nav>
          <button
            type="button" className="flex h-11 w-11 items-center justify-center md:hidden"
            aria-expanded={open} aria-controls="mobile-nav" aria-label={open ? 'Close menu' : 'Open menu'}
            onClick={() => setOpen((v) => !v)}
          >
            {open ? <X /> : <Menu />}
          </button>
        </div>
        {open && (
          <nav id="mobile-nav" className="page flex flex-col border-t border-white/10 py-2 md:hidden" aria-label="Main">
            {LINKS.map((l) => (
              <NavLink key={l.to} to={l.to} className={({ isActive }) => `py-3 text-lg ${isActive ? 'text-white' : 'text-dim'}`}>
                {l.label}
              </NavLink>
            ))}
          </nav>
        )}
      </header>
      <main id="main" className="flex-1"><Outlet /></main>
      <footer className="mt-24 border-t border-white/10">
        <div className="page flex flex-col gap-3 py-8 text-sm text-faint sm:flex-row sm:justify-between">
          <p className="max-w-xl">
            Final-year research project. Traffic shown here is replayed from the public CICIDS2017 dataset, not
            captured from a live network.
          </p>
          <p>Five simulated organisations, one shared model.</p>
        </div>
      </footer>
    </div>
  );
}
