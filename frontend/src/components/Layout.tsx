import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity, BarChart3, Bell, Bot, BriefcaseBusiness, CalendarDays, ChevronDown, GitBranch, LayoutDashboard, LogOut, Mail,
  Menu, Settings, Sparkles, Upload, Users, X,
} from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';
import { timeAgo } from '../lib/format';
import { Avatar, cx } from './ui';

export const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/jobs', label: 'Jobs', icon: BriefcaseBusiness },
  { to: '/candidates', label: 'Candidates', icon: Users },
  { to: '/upload', label: 'Resume Upload', icon: Upload },
  { to: '/matching', label: 'AI Matching', icon: Sparkles },
  { to: '/pipeline', label: 'Recruitment Pipeline', icon: GitBranch },
  { to: '/interviews', label: 'Interviews', icon: CalendarDays },
  { to: '/communications', label: 'Communications', icon: Mail },
  { to: '/agents', label: 'AI Agent Monitor', icon: Bot },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/settings', label: 'Settings', icon: Settings },
];

interface Notif { id: number; title: string; message: string; link?: string; is_read: boolean; created_at: string }

function Notifications() {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<{ unread: number; items: Notif[] }>({ unread: 0, items: [] });
  const nav = useNavigate();
  const ref = useRef<HTMLDivElement>(null);
  const load = () => api.get('/notifications').then((r) => setData(r.data)).catch(() => {});
  useEffect(() => {
    load();
    const t = setInterval(load, 15000);
    const close = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener('mousedown', close);
    return () => { clearInterval(t); document.removeEventListener('mousedown', close); };
  }, []);
  return (
    <div className="relative" ref={ref}>
      <button aria-label="Notifications" onClick={() => setOpen(!open)} className="relative rounded-xl p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-800">
        <Bell className="h-5 w-5" />
        {data.unread > 0 && <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-bold text-white">{data.unread > 9 ? '9+' : data.unread}</span>}
      </button>
      {open && (
        <div className="card fade-in absolute right-0 z-40 mt-2 w-80 overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <span className="text-sm font-semibold">Notifications</span>
            <button className="text-xs font-medium text-brand-600 hover:underline" onClick={() => api.post('/notifications/read-all').then(load)}>Mark all read</button>
          </div>
          <div className="scroll-thin max-h-96 overflow-y-auto">
            {data.items.length === 0 && <p className="p-6 text-center text-sm text-slate-400">You're all caught up</p>}
            {data.items.map((n) => (
              <button key={n.id} onClick={() => { setOpen(false); if (n.link) nav(n.link); }}
                className={cx('block w-full border-b border-slate-50 px-4 py-3 text-left hover:bg-slate-50', !n.is_read && 'bg-brand-50/40')}>
                <p className="text-sm font-medium text-slate-800">{n.title}</p>
                <p className="truncate text-xs text-slate-500">{n.message}</p>
                <p className="mt-0.5 text-[11px] text-slate-400">{timeAgo(n.created_at)}</p>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function UserMenu() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const nav = useNavigate();
  return (
    <div className="relative">
      <button onClick={() => setOpen(!open)} className="flex items-center gap-2 rounded-xl py-1 pl-1 pr-2 hover:bg-slate-100">
        <Avatar name={user?.full_name} size="sm" />
        <div className="hidden text-left md:block">
          <p className="text-sm font-medium leading-tight text-slate-800">{user?.full_name}</p>
          <p className="text-[11px] capitalize leading-tight text-slate-400">{user?.role}</p>
        </div>
        <ChevronDown className="h-4 w-4 text-slate-400" />
      </button>
      {open && (
        <div className="card fade-in absolute right-0 z-40 mt-2 w-48 overflow-hidden py-1" onMouseLeave={() => setOpen(false)}>
          <Link to="/settings" onClick={() => setOpen(false)} className="flex items-center gap-2 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"><Settings className="h-4 w-4" />Settings</Link>
          <button onClick={async () => { await logout(); nav('/login'); }} className="flex w-full items-center gap-2 px-4 py-2 text-sm text-rose-600 hover:bg-rose-50"><LogOut className="h-4 w-4" />Sign out</button>
        </div>
      )}
    </div>
  );
}

export default function Layout() {
  const [mobile, setMobile] = useState(false);
  const sidebar = (
    <div className="flex h-full flex-col">
      <Link to="/" className="flex items-center gap-2.5 px-5 py-5">
        <img src="/logo.svg" className="h-9 w-9" alt="" />
        <div>
          <p className="text-[15px] font-bold tracking-tight text-white">HireFlow AI</p>
          <p className="text-[11px] text-indigo-200/70">Talent acquisition platform</p>
        </div>
      </Link>
      <nav className="scroll-thin flex-1 space-y-0.5 overflow-y-auto px-3 py-2" aria-label="Main">
        {NAV.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} end={to === '/'} onClick={() => setMobile(false)}
            className={({ isActive }) => cx('group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition',
              isActive ? 'bg-white/10 text-white shadow-inner' : 'text-indigo-100/70 hover:bg-white/5 hover:text-white')}>
            <Icon className="h-[18px] w-[18px] shrink-0" />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="m-3 rounded-xl bg-white/5 p-3.5 ring-1 ring-white/10">
        <div className="flex items-center gap-2 text-xs font-semibold text-white"><Activity className="h-3.5 w-3.5 text-emerald-400" />7 agents online</div>
        <p className="mt-1 text-[11px] leading-relaxed text-indigo-200/70">LangGraph orchestration · human approval on every decision</p>
      </div>
    </div>
  );
  return (
    <div className="flex h-full">
      <aside className="hidden w-64 shrink-0 bg-gradient-to-b from-[#1e1b4b] via-[#1e1b4b] to-[#312e81] lg:block">{sidebar}</aside>
      {mobile && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setMobile(false)} />
          <aside className="relative h-full w-64 bg-gradient-to-b from-[#1e1b4b] to-[#312e81]">
            <button className="absolute right-3 top-5 text-white" onClick={() => setMobile(false)} aria-label="Close menu"><X /></button>
            {sidebar}
          </aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200/70 bg-white/80 px-4 backdrop-blur md:px-8">
          <button className="rounded-lg p-2 text-slate-600 lg:hidden" onClick={() => setMobile(true)} aria-label="Open menu"><Menu /></button>
          <div className="hidden text-sm text-slate-400 lg:block">Recruiters stay in control — agents recommend, people decide.</div>
          <div className="flex items-center gap-2">
            <Notifications />
            <UserMenu />
          </div>
        </header>
        <main className="scroll-thin flex-1 overflow-y-auto px-4 py-6 md:px-8 md:py-8">
          <div className="fade-in mx-auto max-w-7xl"><Outlet /></div>
        </main>
      </div>
    </div>
  );
}
