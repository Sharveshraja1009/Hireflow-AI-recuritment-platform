import { useState } from 'react';
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Percent, Trophy, UserCheck, Users } from 'lucide-react';
import { useApi } from '../lib/api';
import { REC_SHORT } from '../lib/format';
import { Card, ErrorState, PageHeader, Skeleton, StatCard, Tabs } from '../components/ui';

interface A {
  applications_over_time: { week: string; applications: number; shortlisted: number }[];
  funnel: { stage: string; count: number }[];
  by_job: { job: string; status: string; applicants: number; shortlisted: number; avg_score: number | null }[];
  recommendations: { recommendation: string; count: number }[];
  score_distribution: { range: string; count: number }[];
  interviews: { status: string; count: number }[];
  communications: { sent: number; pending: number };
  conversion: { applications: number; shortlisted: number; hired: number; shortlist_rate: number; hire_rate: number; interview_to_hire: number };
}

const PALETTE = ['#6366f1', '#8b5cf6', '#06b6d4', '#10b981', '#f59e0b', '#f43f5e'];
const REC_COLORS: Record<string, string> = { strong_match: '#16a34a', potential_match: '#6366f1', needs_review: '#f59e0b', low_alignment: '#f97316' };
const tip = { contentStyle: { borderRadius: 12, border: '1px solid #e2e8f0', fontSize: 12 } };
const axis = { tick: { fontSize: 12, fill: '#64748b' }, axisLine: false, tickLine: false } as const;

export default function Analytics() {
  const [weeks, setWeeks] = useState<'4' | '8' | '12'>('8');
  const { data, loading, error, reload } = useApi<A>(`/analytics?weeks=${weeks}`, [weeks]);
  if (error) return <ErrorState message={error} onRetry={reload} />;
  const c = data?.conversion;
  const chart = (node: React.ReactNode) => (loading || !data ? <Skeleton className="h-64" /> : <ResponsiveContainer width="100%" height={260}>{node as any}</ResponsiveContainer>);
  return (
    <>
      <PageHeader title="Analytics" subtitle="Recruitment performance computed from live application data"
        actions={<Tabs value={weeks} onChange={setWeeks} tabs={[{ key: '4', label: '4 weeks' }, { key: '8', label: '8 weeks' }, { key: '12', label: '12 weeks' }]} />} />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {!c ? Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-[118px]" />) : (<>
          <StatCard label="Applications" value={c.applications} icon={<Users className="h-5 w-5" />} />
          <StatCard label="Shortlist rate" value={`${Math.round(c.shortlist_rate * 100)}%`} icon={<UserCheck className="h-5 w-5" />} tone="violet" hint={`${c.shortlisted} shortlisted`} />
          <StatCard label="Hire conversion" value={`${(c.hire_rate * 100).toFixed(1)}%`} icon={<Percent className="h-5 w-5" />} tone="emerald" hint={`${c.hired} hired`} />
          <StatCard label="Interview → hire" value={`${Math.round(c.interview_to_hire * 100)}%`} icon={<Trophy className="h-5 w-5" />} tone="amber" hint={`${data!.communications.sent} emails sent`} />
        </>)}
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="Applications over time">{chart(
          <AreaChart data={data?.applications_over_time}>
            <defs><linearGradient id="ga" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#6366f1" stopOpacity={0.35} /><stop offset="1" stopColor="#6366f1" stopOpacity={0} /></linearGradient>
              <linearGradient id="gs" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#10b981" stopOpacity={0.3} /><stop offset="1" stopColor="#10b981" stopOpacity={0} /></linearGradient></defs>
            <CartesianGrid vertical={false} stroke="#f1f5f9" /><XAxis dataKey="week" {...axis} /><YAxis allowDecimals={false} {...axis} width={30} /><Tooltip {...tip} /><Legend wrapperStyle={{ fontSize: 12 }} />
            <Area isAnimationActive={false} type="monotone" dataKey="applications" name="Applications" stroke="#6366f1" strokeWidth={2} fill="url(#ga)" />
            <Area isAnimationActive={false} type="monotone" dataKey="shortlisted" name="Shortlisted" stroke="#10b981" strokeWidth={2} fill="url(#gs)" />
          </AreaChart>)}</Card>
        <Card title="Recruitment funnel">{chart(
          <BarChart data={data?.funnel}><CartesianGrid vertical={false} stroke="#f1f5f9" /><XAxis dataKey="stage" {...axis} /><YAxis allowDecimals={false} {...axis} width={30} /><Tooltip {...tip} cursor={{ fill: '#f8fafc' }} />
            <Bar isAnimationActive={false} dataKey="count" name="Candidates" radius={[8, 8, 0, 0]}>{data?.funnel.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}</Bar></BarChart>)}</Card>
        <Card title="Candidates by job">{chart(
          <BarChart data={data?.by_job} layout="vertical" margin={{ left: 20 }}><CartesianGrid horizontal={false} stroke="#f1f5f9" /><XAxis type="number" allowDecimals={false} {...axis} />
            <YAxis type="category" dataKey="job" width={150} {...axis} /><Tooltip {...tip} cursor={{ fill: '#f8fafc' }} /><Legend wrapperStyle={{ fontSize: 12 }} />
            <Bar isAnimationActive={false} dataKey="applicants" name="Applicants" fill="#6366f1" radius={[0, 6, 6, 0]} barSize={14} /><Bar isAnimationActive={false} dataKey="shortlisted" name="Shortlisted" fill="#10b981" radius={[0, 6, 6, 0]} barSize={14} /></BarChart>)}</Card>
        <Card title="Shortlist recommendations">{chart(
          <PieChart><Pie isAnimationActive={false} data={data?.recommendations.map((r) => ({ ...r, name: REC_SHORT[r.recommendation] || r.recommendation }))} dataKey="count" nameKey="name" innerRadius={60} outerRadius={95} paddingAngle={3}>
            {data?.recommendations.map((r) => <Cell key={r.recommendation} fill={REC_COLORS[r.recommendation] || '#94a3b8'} />)}</Pie><Tooltip {...tip} /><Legend wrapperStyle={{ fontSize: 12 }} /></PieChart>)}</Card>
        <Card title="Match score distribution">{chart(
          <BarChart data={data?.score_distribution}><CartesianGrid vertical={false} stroke="#f1f5f9" /><XAxis dataKey="range" {...axis} /><YAxis allowDecimals={false} {...axis} width={30} /><Tooltip {...tip} cursor={{ fill: '#f8fafc' }} />
            <Bar isAnimationActive={false} dataKey="count" name="Applications" fill="#8b5cf6" radius={[8, 8, 0, 0]} /></BarChart>)}</Card>
        <Card title="Interview statistics">{chart(
          <BarChart data={data?.interviews}><CartesianGrid vertical={false} stroke="#f1f5f9" /><XAxis dataKey="status" {...axis} /><YAxis allowDecimals={false} {...axis} width={30} /><Tooltip {...tip} cursor={{ fill: '#f8fafc' }} />
            <Bar isAnimationActive={false} dataKey="count" name="Interviews" radius={[8, 8, 0, 0]}>{data?.interviews.map((_, i) => <Cell key={i} fill={['#f59e0b', '#8b5cf6', '#10b981', '#94a3b8'][i]} />)}</Bar></BarChart>)}</Card>
      </div>
      <Card title="Job performance" className="mt-6">
        {loading || !data ? <Skeleton className="h-32" /> : (
          <table className="w-full text-sm"><thead><tr className="text-left text-xs uppercase tracking-wide text-slate-400"><th className="pb-2 font-medium">Job</th><th className="pb-2 text-right font-medium">Applicants</th><th className="pb-2 text-right font-medium">Shortlisted</th><th className="pb-2 text-right font-medium">Avg. match score</th></tr></thead>
            <tbody className="divide-y divide-slate-100">{data.by_job.map((j) => <tr key={j.job}><td className="py-2.5 font-medium">{j.job}{j.status === 'archived' && <span className="ml-2 text-xs text-slate-400">archived</span>}</td><td className="py-2.5 text-right">{j.applicants}</td><td className="py-2.5 text-right">{j.shortlisted}</td><td className="py-2.5 text-right">{j.avg_score ?? '—'}</td></tr>)}</tbody></table>
        )}
      </Card>
    </>
  );
}
