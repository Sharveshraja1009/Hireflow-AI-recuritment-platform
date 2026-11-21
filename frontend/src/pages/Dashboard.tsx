import { Link } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { ArrowRight, BriefcaseBusiness, CalendarCheck, CheckCircle2, ClipboardCheck, FileStack, Trophy, Upload, Users, XCircle } from 'lucide-react';
import { useApi } from '../lib/api';
import { fmtDate, fmtTime, STATUS_LABELS, timeAgo } from '../lib/format';
import type { AgentEvent } from '../lib/types';
import { RecBadge } from '../components/Assessment';
import { Avatar, Button, Card, EmptyState, ErrorState, PageHeader, Skeleton, StatCard } from '../components/ui';

interface Dash {
  stats: Record<string, number>;
  funnel: { stage: string; count: number }[];
  status_breakdown: { status: string; count: number }[];
  agent_summary: { agent: string; runs: number; success: number; failed: number }[];
  recent_activity: AgentEvent[];
  top_pending: { application_id: number; candidate_id: number; candidate: string; job: string; score: number; recommendation: string }[];
  upcoming_interviews: { id: number; candidate: string; job: string; start: string; interviewer: string; mode: string }[];
}

const FUNNEL_COLORS = ['#6366f1', '#7c6cf3', '#8b5cf6', '#a855f7', '#c084fc', '#16a34a'];

export default function Dashboard() {
  const { data, loading, error, reload } = useApi<Dash>('/dashboard');
  if (error) return <ErrorState message={error} onRetry={reload} />;
  const s = data?.stats;
  return (
    <>
      <PageHeader title="Recruitment overview" subtitle="Live view of your hiring pipeline and agent activity"
        actions={<><Link to="/upload"><Button icon={<Upload className="h-4 w-4" />}>Upload resumes</Button></Link><Link to="/jobs"><Button variant="secondary" icon={<BriefcaseBusiness className="h-4 w-4" />}>Manage jobs</Button></Link></>} />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {loading || !s ? Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-[118px]" />) : (
          <>
            <StatCard label="Total candidates" value={s.total_candidates} icon={<Users className="h-5 w-5" />} hint={`${s.applications_this_week} new applications this week`} />
            <StatCard label="Applications" value={s.total_applications} icon={<FileStack className="h-5 w-5" />} tone="sky" />
            <StatCard label="Active job openings" value={s.active_jobs} icon={<BriefcaseBusiness className="h-5 w-5" />} tone="violet" />
            <StatCard label="Shortlisted" value={s.shortlisted} icon={<CheckCircle2 className="h-5 w-5" />} tone="emerald" hint="Approved by recruiters" />
            <StatCard label="Pending reviews" value={s.pending_reviews} icon={<ClipboardCheck className="h-5 w-5" />} tone="amber" hint="Awaiting human approval" />
            <StatCard label="Interviews scheduled" value={s.interviews_scheduled} icon={<CalendarCheck className="h-5 w-5" />} tone="indigo" />
            <StatCard label="Hired" value={s.hired} icon={<Trophy className="h-5 w-5" />} tone="emerald" />
            <StatCard label="Agent runs (recent)" value={data!.agent_summary.reduce((a, b) => a + b.runs, 0)} icon={<CheckCircle2 className="h-5 w-5" />} tone="rose"
              hint={`${data!.agent_summary.reduce((a, b) => a + b.failed, 0)} failed`} />
          </>
        )}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card title="Recruitment funnel" className="lg:col-span-2">
          {loading || !data ? <Skeleton className="h-64" /> : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={data.funnel} layout="vertical" margin={{ left: 10, right: 20 }}>
                <CartesianGrid horizontal={false} stroke="#f1f5f9" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12, fill: '#64748b' }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="stage" width={90} tick={{ fontSize: 12, fill: '#334155' }} axisLine={false} tickLine={false} />
                <Tooltip cursor={{ fill: '#f8fafc' }} contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0' }} />
                <Bar isAnimationActive={false} dataKey="count" radius={[0, 8, 8, 0]} barSize={22}>{data.funnel.map((_, i) => <Cell key={i} fill={FUNNEL_COLORS[i]} />)}</Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </Card>
        <Card title="Pipeline by status">
          {loading || !data ? <Skeleton className="h-64" /> : (
            <ul className="space-y-2.5">
              {data.status_breakdown.map((r) => {
                const max = Math.max(1, ...data.status_breakdown.map((x) => x.count));
                return (
                  <li key={r.status}>
                    <Link to="/pipeline" className="group block">
                      <div className="flex justify-between text-sm"><span className="text-slate-600 group-hover:text-slate-900">{STATUS_LABELS[r.status]}</span><span className="font-semibold">{r.count}</span></div>
                      <div className="mt-1 h-1.5 rounded-full bg-slate-100"><div className="h-full rounded-full bg-gradient-to-r from-brand-500 to-violet-500" style={{ width: `${(r.count / max) * 100}%` }} /></div>
                    </Link>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card title="Top candidates awaiting your review" action={<Link to="/matching" className="text-xs font-medium text-brand-600 hover:underline">AI Matching</Link>} className="lg:col-span-2">
          {loading || !data ? <Skeleton className="h-48" /> : data.top_pending.length === 0 ? <EmptyState title="Review queue is clear" message="New assessments appear here when the agents finish screening." /> : (
            <ul className="divide-y divide-slate-100">
              {data.top_pending.map((p) => (
                <li key={p.application_id}>
                  <Link to={`/candidates/${p.candidate_id}`} className="flex items-center gap-3 py-3 hover:bg-slate-50/60">
                    <Avatar name={p.candidate} size="sm" />
                    <div className="min-w-0 flex-1"><p className="truncate text-sm font-medium">{p.candidate}</p><p className="truncate text-xs text-slate-500">{p.job}</p></div>
                    <RecBadge rec={p.recommendation} />
                    <span className="w-12 text-right text-sm font-semibold">{Math.round(p.score)}</span>
                    <ArrowRight className="h-4 w-4 text-slate-300" />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title="Upcoming interviews" action={<Link to="/interviews" className="text-xs font-medium text-brand-600 hover:underline">View all</Link>}>
          {loading || !data ? <Skeleton className="h-48" /> : data.upcoming_interviews.length === 0 ? <EmptyState title="No upcoming interviews" /> : (
            <ul className="space-y-3">
              {data.upcoming_interviews.map((i) => (
                <li key={i.id} className="flex gap-3 rounded-xl border border-slate-100 p-3">
                  <div className="flex w-12 shrink-0 flex-col items-center justify-center rounded-lg bg-brand-50 py-1 text-brand-700">
                    <span className="text-[10px] font-semibold uppercase">{new Date(i.start).toLocaleDateString(undefined, { month: 'short' })}</span>
                    <span className="text-lg font-bold leading-none">{new Date(i.start).getDate()}</span>
                  </div>
                  <div className="min-w-0"><p className="truncate text-sm font-medium">{i.candidate}</p><p className="truncate text-xs text-slate-500">{i.job}</p><p className="text-xs text-slate-400">{fmtTime(i.start)} · {i.interviewer}</p></div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="Agent execution summary" action={<Link to="/agents" className="text-xs font-medium text-brand-600 hover:underline">Agent Monitor</Link>}>
          {loading || !data ? <Skeleton className="h-48" /> : (
            <table className="w-full text-sm">
              <thead><tr className="text-left text-xs uppercase tracking-wide text-slate-400"><th className="pb-2 font-medium">Agent</th><th className="pb-2 text-right font-medium">Runs</th><th className="pb-2 text-right font-medium">Success</th><th className="pb-2 text-right font-medium">Failed</th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {data.agent_summary.map((a) => (
                  <tr key={a.agent}><td className="py-2.5 font-medium text-slate-700">{a.agent}</td><td className="py-2.5 text-right">{a.runs}</td>
                    <td className="py-2.5 text-right text-emerald-600">{a.success}</td><td className={`py-2.5 text-right ${a.failed ? 'text-rose-600' : 'text-slate-400'}`}>{a.failed}</td></tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
        <Card title="Recent activity">
          {loading || !data ? <Skeleton className="h-48" /> : data.recent_activity.length === 0 ? <EmptyState title="No activity yet" /> : (
            <ul className="space-y-3">
              {data.recent_activity.map((e) => (
                <li key={e.id} className="flex gap-3">
                  {e.event_type === 'failed' ? <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-500" /> : <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />}
                  <div className="min-w-0"><p className="text-sm text-slate-700">{e.message}</p><p className="text-xs text-slate-400">{e.agent_name} · {timeAgo(e.created_at)}</p></div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
      <p className="mt-6 text-center text-xs text-slate-400">Updated {fmtDate(new Date().toISOString(), true)}</p>
    </>
  );
}
