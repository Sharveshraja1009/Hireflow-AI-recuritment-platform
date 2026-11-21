import { DragEvent, useState } from 'react';
import { Link } from 'react-router-dom';
import { GripVertical } from 'lucide-react';
import { api, errMsg, useApi } from '../lib/api';
import { useAuth } from '../lib/auth';
import { STATUS_TONE } from '../lib/format';
import type { Application, Job, Paged } from '../lib/types';
import { RecBadge } from '../components/Assessment';
import { Avatar, cx, ErrorState, PageHeader, Skeleton, useToast } from '../components/ui';

interface Board { columns: { status: string; label: string; items: Application[] }[] }

const DOT: Record<string, string> = { slate: 'bg-slate-400', sky: 'bg-sky-500', amber: 'bg-amber-500', indigo: 'bg-indigo-500', violet: 'bg-violet-500', cyan: 'bg-cyan-500', emerald: 'bg-emerald-500', green: 'bg-green-600' };

export default function Pipeline() {
  const { can } = useAuth();
  const toast = useToast();
  const [job, setJob] = useState('');
  const jobs = useApi<Paged<Job>>('/jobs?page_size=100');
  const { data, loading, error, reload, setData } = useApi<Board>(`/pipeline${job ? `?job_id=${job}` : ''}`, [job]);
  const [over, setOver] = useState<string | null>(null);

  const move = async (appId: number, status: string) => {
    if (!data) return;
    const app = data.columns.flatMap((c) => c.items).find((a) => a.id === appId);
    if (!app || app.status === status) return;
    // optimistic update
    setData({ columns: data.columns.map((c) => ({ ...c, items: c.status === status ? [{ ...app, status }, ...c.items] : c.items.filter((a) => a.id !== appId) })) });
    try {
      await api.patch(`/applications/${appId}/status`, { status });
      toast('success', `${app.candidate?.full_name} moved`);
    } catch (e) { toast('error', errMsg(e)); }
    reload(true);
  };

  const onDrop = (e: DragEvent, status: string) => { e.preventDefault(); setOver(null); const id = Number(e.dataTransfer.getData('text/plain')); if (id) move(id, status); };

  return (
    <>
      <PageHeader title="Recruitment pipeline" subtitle={can('recruiter') ? 'Drag candidates between stages. Every move is recorded in the audit log.' : 'Pipeline overview'}
        actions={<select aria-label="Filter by job" className="input !w-64" value={job} onChange={(e) => setJob(e.target.value)}>
          <option value="">All jobs</option>{jobs.data?.items.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}</select>} />
      {error ? <ErrorState message={error} onRetry={reload} /> : (
        <div className="scroll-thin -mx-4 flex gap-4 overflow-x-auto px-4 pb-4 md:-mx-8 md:px-8">
          {(loading || !data ? Array.from({ length: 9 }).map((_, i) => ({ status: String(i), label: '', items: [] as Application[] })) : data.columns).map((col) => (
            <div key={col.status} onDragOver={(e) => { e.preventDefault(); setOver(col.status); }} onDragLeave={() => setOver(null)} onDrop={(e) => onDrop(e, col.status)}
              className={cx('flex w-72 shrink-0 flex-col rounded-2xl bg-slate-100/80 p-3 transition', over === col.status && 'bg-brand-100/70 ring-2 ring-brand-300')} data-testid={`column-${col.status}`}>
              {loading ? <Skeleton className="h-64" /> : (
                <>
                  <div className="mb-3 flex items-center justify-between px-1">
                    <span className="flex items-center gap-2 text-sm font-semibold text-slate-700"><span className={cx('h-2 w-2 rounded-full', DOT[STATUS_TONE[col.status]])} />{col.label}</span>
                    <span className="rounded-full bg-white px-2 py-0.5 text-xs font-semibold text-slate-500">{col.items.length}</span>
                  </div>
                  <div className="scroll-thin flex max-h-[68vh] min-h-24 flex-col gap-2.5 overflow-y-auto">
                    {col.items.map((a) => (
                      <div key={a.id} draggable={can('recruiter')} onDragStart={(e) => e.dataTransfer.setData('text/plain', String(a.id))}
                        className="card hover-lift group cursor-grab p-3.5 active:cursor-grabbing">
                        <div className="flex items-start gap-2.5">
                          <Avatar name={a.candidate?.full_name} size="sm" />
                          <div className="min-w-0 flex-1">
                            <Link to={`/candidates/${a.candidate_id}`} className="block truncate text-sm font-medium hover:text-brand-600">{a.candidate?.full_name}</Link>
                            <p className="truncate text-xs text-slate-500">{a.job?.title}</p>
                          </div>
                          {can('recruiter') && <GripVertical className="h-4 w-4 text-slate-300 opacity-0 group-hover:opacity-100" />}
                        </div>
                        <div className="mt-3 flex items-center justify-between">
                          <RecBadge rec={a.recommendation} />
                          <span className="text-sm font-semibold text-slate-700">{a.score != null ? Math.round(a.score) : '—'}</span>
                        </div>
                      </div>
                    ))}
                    {col.items.length === 0 && <p className="py-6 text-center text-xs text-slate-400">No candidates</p>}
                  </div>
                </>
              )}
            </div>
          ))}
        </div>
      )}
    </>
  );
}
