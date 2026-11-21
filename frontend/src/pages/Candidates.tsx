import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Filter, Search, Upload, Users } from 'lucide-react';
import { useApi } from '../lib/api';
import { PIPELINE_STATUSES, STATUS_LABELS, timeAgo } from '../lib/format';
import type { CandidateBrief, Job, Paged } from '../lib/types';
import { Avatar, Button, EmptyState, ErrorState, PageHeader, Pagination, SkeletonRows, SkillChip, StatusBadge } from '../components/ui';

type Row = CandidateBrief & { application_count: number; best_score: number | null; statuses: string[]; jobs: { id: number; title: string; status: string }[] };

export default function Candidates() {
  const nav = useNavigate();
  const [q, setQ] = useState('');
  const [skill, setSkill] = useState('');
  const [job, setJob] = useState('');
  const [status, setStatus] = useState('');
  const [minExp, setMinExp] = useState('');
  const [page, setPage] = useState(1);
  const params = new URLSearchParams({ page: String(page), page_size: '15' });
  if (q) params.set('q', q);
  if (skill) params.set('skill', skill);
  if (job) params.set('job_id', job);
  if (status) params.set('status', status);
  if (minExp) params.set('min_experience', minExp);
  const { data, loading, error, reload } = useApi<Paged<Row>>(`/candidates?${params}`, [params.toString()]);
  const jobs = useApi<Paged<Job>>('/jobs?page_size=100');
  const reset = (fn: (v: string) => void) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => { fn(e.target.value); setPage(1); };
  const filtered = q || skill || job || status || minExp;

  return (
    <>
      <PageHeader title="Candidates" subtitle={data ? `${data.total} candidate profiles extracted by the Resume Intelligence Agent` : 'Candidate profiles'}
        actions={<Button icon={<Upload className="h-4 w-4" />} onClick={() => nav('/upload')}>Upload resumes</Button>} />
      <div className="card mb-5 grid gap-3 p-4 md:grid-cols-5">
        <div className="relative md:col-span-2"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" /><input aria-label="Search candidates" className="input pl-9" placeholder="Search name, email, title, location" value={q} onChange={reset(setQ)} /></div>
        <input aria-label="Skill filter" className="input" placeholder="Skill (e.g. React)" value={skill} onChange={reset(setSkill)} />
        <select aria-label="Job filter" className="input" value={job} onChange={reset(setJob)}>
          <option value="">All jobs</option>{jobs.data?.items.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}
        </select>
        <div className="flex gap-2">
          <select aria-label="Status filter" className="input" value={status} onChange={reset(setStatus)}>
            <option value="">Any status</option>{PIPELINE_STATUSES.map((s) => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
          </select>
          <input aria-label="Minimum experience" className="input !w-20" type="number" min={0} placeholder="Yrs" value={minExp} onChange={reset(setMinExp)} />
        </div>
      </div>
      <div className="card overflow-hidden">
        {error ? <div className="p-5"><ErrorState message={error} onRetry={reload} /></div> : loading ? <div className="p-5"><SkeletonRows rows={8} /></div> : !data?.items.length ? (
          <EmptyState icon={filtered ? <Filter className="h-7 w-7" /> : <Users className="h-7 w-7" />} title={filtered ? 'No candidates match these filters' : 'No candidates yet'}
            message={filtered ? 'Try broadening your search.' : 'Upload resumes to build your talent pool.'}
            action={!filtered && <Button onClick={() => nav('/upload')}>Upload resumes</Button>} />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-slate-50/80"><tr className="text-left text-xs uppercase tracking-wide text-slate-500">
                  <th className="px-5 py-3 font-medium">Candidate</th><th className="px-3 py-3 font-medium">Experience</th><th className="px-3 py-3 font-medium">Top skills</th>
                  <th className="px-3 py-3 font-medium">Applications</th><th className="px-3 py-3 font-medium">Best score</th><th className="px-5 py-3 font-medium">Added</th></tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((c) => (
                    <tr key={c.id} className="cursor-pointer transition hover:bg-brand-50/30" onClick={() => nav(`/candidates/${c.id}`)}>
                      <td className="px-5 py-3.5"><div className="flex items-center gap-3"><Avatar name={c.full_name} size="sm" /><div className="min-w-0"><p className="font-medium text-slate-900">{c.full_name}</p><p className="truncate text-xs text-slate-500">{c.headline || c.email || '—'}</p></div></div></td>
                      <td className="px-3 py-3.5 text-slate-600">{c.total_experience_years != null ? `${c.total_experience_years} yrs` : '—'}</td>
                      <td className="px-3 py-3.5"><div className="flex max-w-xs flex-wrap gap-1">{c.skills.slice(0, 4).map((s) => <SkillChip key={s} name={s} />)}{c.skills.length > 4 && <span className="text-xs text-slate-400">+{c.skills.length - 4}</span>}</div></td>
                      <td className="px-3 py-3.5"><div className="flex flex-col gap-1">{c.jobs.slice(0, 2).map((j) => <div key={j.id} className="flex items-center gap-2"><span className="max-w-36 truncate text-xs text-slate-600">{j.title}</span><StatusBadge status={j.status} /></div>)}{!c.jobs.length && <span className="text-xs text-slate-400">Talent pool</span>}</div></td>
                      <td className="px-3 py-3.5 font-semibold">{c.best_score != null ? Math.round(c.best_score) : '—'}</td>
                      <td className="px-5 py-3.5 text-xs text-slate-400">{timeAgo(c.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage} />
          </>
        )}
      </div>
    </>
  );
}
