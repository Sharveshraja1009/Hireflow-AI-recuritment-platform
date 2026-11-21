import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Pencil, RefreshCw, Sparkles, Upload } from 'lucide-react';
import { api, errMsg, useApi } from '../lib/api';
import { useAuth } from '../lib/auth';
import { fmtDate } from '../lib/format';
import type { Application, Job, Requirement } from '../lib/types';
import { RecBadge } from '../components/Assessment';
import { Avatar, Badge, Button, Card, EmptyState, ErrorState, PageHeader, SkeletonRows, SkillChip, StatusBadge, useToast } from '../components/ui';
import { JobForm } from './Jobs';

type Detail = Job & { requirement: Requirement | null; applicants: Application[] };

export default function JobDetail() {
  const { id } = useParams();
  const { can } = useAuth();
  const toast = useToast();
  const nav = useNavigate();
  const { data, loading, error, reload } = useApi<Detail>(`/jobs/${id}`, [id]);
  const [edit, setEdit] = useState(false);
  const [busy, setBusy] = useState(false);
  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (loading || !data) return <SkeletonRows rows={6} />;
  const req = data.requirement;
  const reanalyze = async () => {
    setBusy(true);
    try { await api.post(`/jobs/${data.id}/analyze`); toast('success', 'Job criteria refreshed'); reload(); } catch (e) { toast('error', errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <>
      <Link to="/jobs" className="mb-4 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800"><ArrowLeft className="h-4 w-4" />All jobs</Link>
      <PageHeader title={data.title} subtitle={<span>{data.department} · {data.location} · {data.employment_type} · <Badge tone={data.status === 'open' ? 'green' : 'slate'}>{data.status}</Badge></span>}
        actions={can('recruiter') && <>
          {data.status === 'open' && <Button icon={<Upload className="h-4 w-4" />} onClick={() => nav(`/upload?job=${data.id}`)}>Upload resumes</Button>}
          <Button variant="secondary" icon={<Sparkles className="h-4 w-4" />} onClick={() => nav(`/matching?job=${data.id}`)}>Compare candidates</Button>
          <Button variant="secondary" icon={<Pencil className="h-4 w-4" />} onClick={() => setEdit(true)}>Edit</Button>
        </>} />
      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Structured criteria" className="lg:col-span-1"
          action={can('recruiter') && <Button variant="ghost" size="sm" loading={busy} icon={<RefreshCw className="h-3.5 w-3.5" />} onClick={reanalyze}>Re-analyse</Button>}>
          {!req ? <p className="text-sm text-slate-500">Not analysed yet.</p> : (
            <div className="space-y-4 text-sm">
              {req.summary && <p className="text-slate-600">{req.summary}</p>}
              <div><p className="label">Required skills</p><div className="flex flex-wrap gap-1.5">{req.required_skills.map((s) => <SkillChip key={s} name={s} tone="indigo" />)}</div></div>
              <div><p className="label">Preferred skills</p><div className="flex flex-wrap gap-1.5">{req.preferred_skills.length ? req.preferred_skills.map((s) => <SkillChip key={s} name={s} />) : <span className="text-slate-400">None</span>}</div></div>
              <div className="grid grid-cols-2 gap-3">
                <div><p className="label">Min. experience</p><p className="font-medium">{req.min_experience_years} years</p></div>
                <div><p className="label">Education</p><p className="font-medium">{req.education || 'Not specified'}</p></div>
              </div>
              {req.responsibilities.length > 0 && <div><p className="label">Responsibilities</p><ul className="list-disc space-y-1 pl-5 text-slate-600">{req.responsibilities.map((r) => <li key={r}>{r}</li>)}</ul></div>}
              <p className="text-xs text-slate-400">Analysed by the Job Analysis Agent · {fmtDate(req.updated_at)}</p>
            </div>
          )}
        </Card>
        <Card title={`Applicants (${data.applicants.length})`} className="lg:col-span-2">
          {data.applicants.length === 0 ? <EmptyState title="No applicants yet" message="Upload resumes for this job to start the screening workflow." /> : (
            <div className="-mx-5 overflow-x-auto">
              <table className="w-full text-sm">
                <thead><tr className="border-b border-slate-100 text-left text-xs uppercase tracking-wide text-slate-400">
                  <th className="px-5 pb-2 font-medium">Candidate</th><th className="pb-2 font-medium">Score</th><th className="pb-2 font-medium">Assessment</th><th className="pb-2 pr-5 font-medium">Status</th></tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {data.applicants.map((a) => (
                    <tr key={a.id} className="cursor-pointer hover:bg-slate-50/70" onClick={() => nav(`/candidates/${a.candidate_id}`)}>
                      <td className="px-5 py-3"><div className="flex items-center gap-3"><Avatar name={a.candidate?.full_name} size="sm" /><div><p className="font-medium">{a.candidate?.full_name}</p><p className="text-xs text-slate-500">{a.candidate?.total_experience_years ?? '—'} yrs experience</p></div></div></td>
                      <td className="py-3 font-semibold">{a.score != null ? Math.round(a.score) : '—'}</td>
                      <td className="py-3"><RecBadge rec={a.recommendation} /></td>
                      <td className="py-3 pr-5"><StatusBadge status={a.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
        <Card title="Job description" className="lg:col-span-3"><pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-700">{data.description}</pre></Card>
      </div>
      <JobForm open={edit} job={data} onClose={() => setEdit(false)} onSaved={() => reload()} />
    </>
  );
}
