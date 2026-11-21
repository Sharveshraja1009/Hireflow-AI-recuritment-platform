import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Columns3, Sparkles, X } from 'lucide-react';
import { api, errMsg, useApi } from '../lib/api';
import { pct } from '../lib/format';
import type { Application, Approval, Job, Paged } from '../lib/types';
import { ApplicationActions, AssessmentPanel, RecBadge } from '../components/Assessment';
import { Avatar, Button, Card, cx, EmptyState, ErrorState, Modal, PageHeader, ScoreRing, SkeletonRows, SkillChip, StatusBadge } from '../components/ui';

function CompareTable({ items }: { items: Application[] }) {
  const rows: [string, (a: Application) => React.ReactNode][] = [
    ['Overall score', (a) => <ScoreRing score={a.score} size={56} />],
    ['Recommendation', (a) => <RecBadge rec={a.recommendation} />],
    ['Required skills', (a) => pct(a.assessment?.required_coverage)],
    ['Preferred skills', (a) => pct(a.assessment?.preferred_coverage)],
    ['Experience alignment', (a) => `${pct(a.assessment?.experience_alignment)} · ${a.candidate?.total_experience_years ?? '—'} yrs`],
    ['Education alignment', (a) => pct(a.assessment?.education_alignment)],
    ['Matching skills', (a) => <div className="flex flex-wrap justify-center gap-1">{[...(a.assessment?.matched_required || []), ...(a.assessment?.matched_preferred || [])].map((s) => <SkillChip key={s} name={s} tone="green" />)}</div>],
    ['Missing required', (a) => <div className="flex flex-wrap justify-center gap-1">{a.assessment?.missing_required.length ? a.assessment.missing_required.map((s) => <SkillChip key={s} name={s} tone="rose" />) : <span className="text-slate-400">None</span>}</div>],
    ['Points to verify', (a) => a.assessment?.uncertainties.length || 0],
    ['Status', (a) => <StatusBadge status={a.status} />],
  ];
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead><tr><th className="w-40" />{items.map((a) => (
          <th key={a.id} className="px-3 pb-4 text-center align-bottom"><div className="flex flex-col items-center gap-2"><Avatar name={a.candidate?.full_name} /><Link to={`/candidates/${a.candidate_id}`} className="font-semibold hover:text-brand-600">{a.candidate?.full_name}</Link></div></th>))}</tr></thead>
        <tbody className="divide-y divide-slate-100">{rows.map(([label, fn]) => (
          <tr key={label}><td className="py-3 pr-3 text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</td>{items.map((a) => <td key={a.id} className="px-3 py-3 text-center">{fn(a)}</td>)}</tr>))}</tbody>
      </table>
    </div>
  );
}

export default function Matching() {
  const [params, setParams] = useSearchParams();
  const jobs = useApi<Paged<Job>>('/jobs?page_size=100');
  const jobId = params.get('job') || '';
  useEffect(() => {
    if (!jobId && jobs.data?.items.length) setParams({ job: String(jobs.data.items[0].id) }, { replace: true });
  }, [jobId, jobs.data, setParams]);
  const ranked = useApi<{ job: { id: number; title: string }; items: Application[] }>(jobId ? `/matching/job/${jobId}` : null, [jobId]);
  const approvals = useApi<{ items: Approval[] }>('/approvals?status=pending&approval_type=shortlist');
  const [selected, setSelected] = useState<number | null>(null);
  const [checked, setChecked] = useState<number[]>([]);
  const [compare, setCompare] = useState<Application[] | null>(null);
  const [cmpErr, setCmpErr] = useState<string | null>(null);
  useEffect(() => { setSelected(null); setChecked([]); }, [jobId]);
  const items = ranked.data?.items || [];
  const current = items.find((a) => a.id === selected) || items[0];

  const runCompare = async () => {
    setCmpErr(null);
    try { setCompare((await api.get(`/matching/compare?application_ids=${checked.join(',')}`)).data.items); } catch (e) { setCmpErr(errMsg(e)); }
  };
  const toggle = (id: number) => setChecked((c) => (c.includes(id) ? c.filter((x) => x !== id) : c.length >= 4 ? c : [...c, id]));
  const refresh = () => { ranked.reload(true); approvals.reload(true); };

  return (
    <>
      <PageHeader title="AI Matching" subtitle="Explainable, job-related scoring. Select up to four candidates to compare side by side."
        actions={<>
          <select aria-label="Select job" className="input !w-72" value={jobId} onChange={(e) => setParams({ job: e.target.value })}>
            {jobs.data?.items.map((j) => <option key={j.id} value={j.id}>{j.title}{j.status === 'archived' ? ' (archived)' : ''}</option>)}
          </select>
          <Button variant="secondary" icon={<Columns3 className="h-4 w-4" />} disabled={checked.length < 2} onClick={runCompare}>Compare ({checked.length})</Button>
        </>} />
      {cmpErr && <p className="mb-4 text-sm text-rose-600">{cmpErr}</p>}
      {ranked.error ? <ErrorState message={ranked.error} onRetry={ranked.reload} /> : ranked.loading || jobs.loading ? <SkeletonRows rows={6} /> : !items.length ? (
        <div className="card"><EmptyState icon={<Sparkles className="h-7 w-7" />} title="No candidates matched to this job yet" message="Upload resumes for this job or match existing candidates from their profile." action={<Link to={`/upload?job=${jobId}`}><Button>Upload resumes</Button></Link>} /></div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="card overflow-hidden lg:col-span-2">
            <div className="border-b border-slate-100 px-5 py-3 text-xs font-semibold uppercase tracking-wide text-slate-500">Ranked candidates · {items.length}</div>
            <ul className="scroll-thin max-h-[75vh] divide-y divide-slate-100 overflow-y-auto">
              {items.map((a, idx) => (
                <li key={a.id} className={cx('flex items-center gap-3 px-4 py-3 transition', current?.id === a.id ? 'bg-brand-50/60' : 'hover:bg-slate-50')}>
                  <input type="checkbox" aria-label={`Compare ${a.candidate?.full_name}`} className="h-4 w-4 accent-brand-600" checked={checked.includes(a.id)} onChange={() => toggle(a.id)} />
                  <button className="flex min-w-0 flex-1 items-center gap-3 text-left" onClick={() => setSelected(a.id)}>
                    <span className="w-5 text-xs font-semibold text-slate-400">#{idx + 1}</span>
                    <Avatar name={a.candidate?.full_name} size="sm" />
                    <div className="min-w-0 flex-1"><p className="truncate text-sm font-medium">{a.candidate?.full_name}</p><div className="mt-0.5 flex items-center gap-2"><RecBadge rec={a.recommendation} /></div></div>
                    <ScoreRing score={a.score} size={44} />
                  </button>
                </li>
              ))}
            </ul>
          </div>
          {current && (
            <Card className="lg:col-span-3" title={<span className="flex items-center gap-2"><Link className="hover:text-brand-600" to={`/candidates/${current.candidate_id}`}>{current.candidate?.full_name}</Link><StatusBadge status={current.status} /></span>}
              action={<ApplicationActions app={current} approvals={approvals.data?.items} onChange={refresh} />}>
              {current.recommendation_summary && <p className="mb-5 rounded-xl bg-brand-50/50 p-4 text-sm text-slate-700">{current.recommendation_summary}</p>}
              {current.assessment && <AssessmentPanel a={current.assessment} />}
            </Card>
          )}
        </div>
      )}
      <Modal open={!!compare} onClose={() => setCompare(null)} title={`Compare candidates — ${ranked.data?.job.title || ''}`} wide
        footer={<Button variant="secondary" icon={<X className="h-4 w-4" />} onClick={() => setCompare(null)}>Close</Button>}>
        {compare && <CompareTable items={compare} />}
      </Modal>
    </>
  );
}
