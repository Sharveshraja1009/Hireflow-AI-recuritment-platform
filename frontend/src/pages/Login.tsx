import { FormEvent, useState } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Bot, GitBranch, Lock, Mail, ShieldCheck, Sparkles } from 'lucide-react';
import { errMsg } from '../lib/api';
import { useAuth } from '../lib/auth';
import { Button } from '../components/ui';

export default function Login() {
  const { login, user } = useAuth();
  const nav = useNavigate();
  const loc = useLocation() as { state?: { from?: string } };
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to="/" replace />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email, password);
      nav(loc.state?.from || '/', { replace: true });
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-full lg:grid-cols-2">
      <div className="relative hidden overflow-hidden bg-gradient-to-br from-[#1e1b4b] via-[#312e81] to-[#4c1d95] p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-violet-500/30 blur-3xl" />
        <div className="absolute -bottom-32 -left-16 h-96 w-96 rounded-full bg-indigo-400/20 blur-3xl" />
        <div className="relative flex items-center gap-3">
          <img src="/logo.svg" className="h-10 w-10" alt="" />
          <span className="text-xl font-bold tracking-tight">HireFlow AI</span>
        </div>
        <div className="relative max-w-md">
          <h1 className="text-4xl font-semibold leading-tight tracking-tight">Seven AI agents. One accountable hiring team.</h1>
          <p className="mt-4 text-indigo-100/80">Resume intake, profile intelligence, job analysis, explainable matching, decision support, scheduling and communication — orchestrated end to end, with recruiters approving every consequential step.</p>
          <div className="mt-8 grid grid-cols-2 gap-3 text-sm">
            {[[Bot, '7 specialised agents'], [GitBranch, 'LangGraph orchestration'], [Sparkles, 'Explainable scoring'], [ShieldCheck, 'Human approval gates']].map(([Icon, t]: any) => (
              <div key={t} className="flex items-center gap-2 rounded-xl bg-white/10 px-3 py-2.5 ring-1 ring-white/10"><Icon className="h-4 w-4 text-indigo-200" />{t}</div>
            ))}
          </div>
        </div>
        <p className="relative text-xs text-indigo-200/60">Fair, job-related assessment. No automatic rejections.</p>
      </div>
      <div className="flex items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm" aria-label="Sign in">
          <div className="mb-8 flex items-center gap-3 lg:hidden"><img src="/logo.svg" className="h-9 w-9" alt="" /><span className="text-lg font-bold">HireFlow AI</span></div>
          <h2 className="text-2xl font-semibold tracking-tight">Welcome back</h2>
          <p className="mt-1 text-sm text-slate-500">Sign in to your recruitment workspace</p>
          <div className="mt-8 space-y-4">
            <label className="block">
              <span className="label">Email</span>
              <div className="relative"><Mail className="absolute left-3 top-3 h-4 w-4 text-slate-400" />
                <input className="input pl-9" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" /></div>
            </label>
            <label className="block">
              <span className="label">Password</span>
              <div className="relative"><Lock className="absolute left-3 top-3 h-4 w-4 text-slate-400" />
                <input className="input pl-9" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" /></div>
            </label>
            {error && <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p>}
            <Button type="submit" loading={busy} className="w-full">Sign in</Button>
          </div>
          <div className="mt-6 rounded-xl border border-slate-200 bg-white p-3.5 text-xs text-slate-500">
            <p className="font-semibold text-slate-700">Administrator account</p>
            <p className="mt-1">admin@hireflow.ai · HireFlow@2026</p>
            <button type="button" className="mt-2 font-medium text-brand-600 hover:underline" onClick={() => { setEmail('admin@hireflow.ai'); setPassword('HireFlow@2026'); }}>Use these credentials</button>
          </div>
        </form>
      </div>
    </div>
  );
}
