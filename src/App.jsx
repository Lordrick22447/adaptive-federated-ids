import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import Home from './pages/Home';
import CheckLog from './pages/CheckLog';
import Detect from './pages/Detect';
import HowItWorks from './pages/HowItWorks';
import Results from './pages/Results';

// Addresses of the earlier dashboard pages.
const MOVED = {
  'intrusion-detection': '/detect',
  'federated-network': '/how-it-works',
  'client-analysis': '/how-it-works',
  'system-info': '/how-it-works',
  dataset: '/how-it-works',
  'global-model': '/results',
  experiments: '/results',
};

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Home />} />
          <Route path="detect" element={<Detect />} />
          <Route path="check-log" element={<CheckLog />} />
          <Route path="how-it-works" element={<HowItWorks />} />
          <Route path="results" element={<Results />} />
          {Object.entries(MOVED).map(([from, to]) => (
            <Route key={from} path={from} element={<Navigate to={to} replace />} />
          ))}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
