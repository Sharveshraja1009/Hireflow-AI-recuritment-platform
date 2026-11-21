import { Link, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import { EmptyState, Button } from './components/ui';
import { RequireAuth } from './lib/auth';
import AgentMonitor from './pages/AgentMonitor';
import Analytics from './pages/Analytics';
import CandidateDetail from './pages/CandidateDetail';
import Candidates from './pages/Candidates';
import Communications from './pages/Communications';
import Dashboard from './pages/Dashboard';
import Interviews from './pages/Interviews';
import JobDetail from './pages/JobDetail';
import Jobs from './pages/Jobs';
import Login from './pages/Login';
import Matching from './pages/Matching';
import Pipeline from './pages/Pipeline';
import SettingsPage from './pages/Settings';
import UploadPage from './pages/Upload';

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<RequireAuth><Layout /></RequireAuth>}>
        <Route index element={<Dashboard />} />
        <Route path="jobs" element={<Jobs />} />
        <Route path="jobs/:id" element={<JobDetail />} />
        <Route path="candidates" element={<Candidates />} />
        <Route path="candidates/:id" element={<CandidateDetail />} />
        <Route path="upload" element={<UploadPage />} />
        <Route path="matching" element={<Matching />} />
        <Route path="pipeline" element={<Pipeline />} />
        <Route path="interviews" element={<Interviews />} />
        <Route path="communications" element={<Communications />} />
        <Route path="agents" element={<AgentMonitor />} />
        <Route path="analytics" element={<Analytics />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<div className="card"><EmptyState title="Page not found" message="The page you're looking for doesn't exist." action={<Link to="/"><Button>Go to dashboard</Button></Link>} /></div>} />
      </Route>
    </Routes>
  );
}
