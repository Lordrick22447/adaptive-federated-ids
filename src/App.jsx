import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Layout from './components/layout/Layout';
import Overview from './pages/Overview';
import FederatedNetwork from './pages/FederatedNetwork';
import ClientAnalysis from './pages/ClientAnalysis';
import GlobalModel from './pages/GlobalModel';
import IntrusionDetection from './pages/IntrusionDetection';
import Dataset from './pages/Dataset';
import Experiments from './pages/Experiments';
import SystemInformation from './pages/SystemInformation';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Overview />} />
          <Route path="federated-network" element={<FederatedNetwork />} />
          <Route path="client-analysis" element={<ClientAnalysis />} />
          <Route path="global-model" element={<GlobalModel />} />
          <Route path="intrusion-detection" element={<IntrusionDetection />} />
          <Route path="dataset" element={<Dataset />} />
          <Route path="experiments" element={<Experiments />} />
          <Route path="system-info" element={<SystemInformation />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
