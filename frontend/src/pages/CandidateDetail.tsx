import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { AlertTriangle, ArrowLeft, Award, BriefcaseBusiness, Download, FileText, FolderGit2, GraduationCap, Linkedin, Mail, MapPin, Phone, Plus, Trash2, Trophy } from 'lucide-react';
import { api, downloadFile, errMsg, fetchBlobUrl, useApi } from '../lib/api';
import { useAuth } from '../lib/auth';
import { COMM_LABELS, fmtDate, fmtSlot, fileSize } from '../lib/format';
import type { Application, Approval, Assessment, CandidateBrief, Communication, Interview, Job, Paged, Resume } from '../lib/types';
import { ApplicationActions, AssessmentPanel, RecBadge } from '../components/Assessment';
import { Avatar, Badge, Button, Card, EmptyState, ErrorState, Field, Modal, SkeletonRows, SkillChip, StatusBadge, Tabs, useToast } from '../components/ui';

interface Detail extends CandidateBrief {
  linkedin?: string | null;
  profile: null | {
    headline?: string; summary?: string; skills: string[]; total_experience_years?: number; missing_fields: string[];
    education: { degree: string; institution?: string; year?: string }[];
    experience: { title: string; company?: string; period?: string; current?: boolean; highlights: string[] }[];
    projects: { name: string; description?: string; technologies?: string[] }[];
    certifications: string[]; achievements: string[];
  };
  resumes: Resume[];
  applications: Application[];
  assessment_history: Assessment[];
  communications: Communication[];
  interviews: Interview[];
}

function ResumePreview({ resume }: { resume: Resume }) {
  const [url, setUrl] = useState<string | null>(null);
  const [text, setText] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let href: string | null = null;
    setErr(null);
    if (resume.file_type === 'pdf') fetchBlobUrl(`/resumes/${resume.id}/file`).then((u) => { href = u; setUrl(u); }).catch((e) => setErr(errMsg(e)));
    else api.get(`/resumes/${resume.id}`).then((r) => setText(r.data.raw_text)).catch((e) => setErr(errMsg(e)));
    return () => { if (href) URL.revokeObjectURL(href); };
  }, [resume.id, resume.file_type]);
  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm"><FileText className="h-4 w-4 text-slate-400" /><span className="font-medium">{resume.original_filename}</span><span className="text-slate-400">{fileSize(resume.size_bytes)}</span></div>
        <Button variant="secondary" size="sm" icon={<Download className="h-3.5 w-3.5" />} onClick={() => downloadFile(`/resumes/${resume.id}/file`, resume.original_filename)}>Download</Button>
      </div>
      {err ? <ErrorState message={err} /> : resume.file_type === 'pdf' ? (url ? <iframe title="Resume preview" src={url} className="h-[720px] w-full rounded-xl border border-slate-200" /> : <SkeletonRows rows={6} />) :
        text == null ? <SkeletonRows rows={6} /> : <pre className="max-h-[720px] overflow-auto whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50 p-5 font-sans text-sm leading-relaxed text-slate-700">{text}</pre>}
    </div>
  );
}

export default function CandidateDetail() {
  const { id } = useParams();
  const { can } = useAuth();
  const toast = useToast();
  const { data, loading, error, reload } = useApi<Detail>(`/candidates/${id}`, [id]);
  const approvals = useApi<{ items: Approval[] }>('/approvals?status=pending&approval_type=shortlist');
  const jobs = useApi<Paged<Job>>('/jobs?status=open&page_size=100');
  const [tab, setTab] = useState<'assessments' | 'profile' | 'resume' | 'history'>('assessments');
  const [applyOpen, setApplyOpen] = useState(false);
  const [applyJob, setApplyJob] = useState('');
  const [busy, setBusy] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const nav = useNavigate();
  const refresh = () => { reload(true); approvals.reload(true); };
  const remove = async () => {
    setBusy(true);
    try { await api.delete(`/candidates/${id}`); toast('success', 'Candidate and all related data deleted'); nav('/candidates'); }
    catch (e) { toast('error', errMsg(e)); setBusy(false); }
  };

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (loading || !data) return <SkeletonRows rows={8} />;
  const p = data.profile;
  const appliedIds = new Set(data.applications.map((a) => a.job_id));

  const apply = async () => {
    setBusy(true);
    try {
      await api.post(`/candidates/${data.id}/apply`, { job_id: Number(applyJob) });
      toast('success', 'Matching workflow complete — assessment added');
      setApplyOpen(false);
      refresh();
    } catch (e) { toast('error', errMsg(e)); } finally { setBusy(false); }
  };

  return (
    <>
      <Link to="/candidates" className="mb-4 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800"><ArrowLeft className="h-4 w-4" />All candidates</Link>
      <div className="card mb-6 overflow-hidden">
        <div className="h-20 bg-gradient-to-r from-brand-500 via-violet-500 to-fuchsia-500" />
        <div className="flex flex-col gap-4 px-6 pb-6 sm:flex-row sm:items-end sm:justify-between">
          <div className="-mt-8 flex items-end gap-4">
            <div className="rounded-full ring-4 ring-white"><Avatar name={data.full_name} size="lg" /></div>
            <div className="pb-1">
              <h1 className="text-xl font-semibold tracking-tight">{data.full_name}</h1>
              <p className="text-sm text-slate-500">{p?.headline || 'Candidate'}{p?.total_experience_years != null && ` · ${p.total_experience_years} years experience`}</p>
            </div>
          </div>
          <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-slate-600">
            {data.email && <a href={`mailto:${data.email}`} className="inline-flex items-center gap-1.5 hover:text-brand-600"><Mail className="h-4 w-4" />{data.email}</a>}
            {data.phone && <span className="inline-flex items-center gap-1.5"><Phone className="h-4 w-4" />{data.phone}</span>}
            {data.location && <span className="inline-flex items-center gap-1.5"><MapPin className="h-4 w-4" />{data.location}</span>}
            {data.linkedin && <span className="inline-flex items-center gap-1.5"><Linkedin className="h-4 w-4" />{data.linkedin}</span>}
          </div>
        </div>
      </div>

      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <Tabs value={tab} onChange={setTab} tabs={[
          { key: 'assessments', label: `Assessments (${data.applications.length})` }, { key: 'profile', label: 'Profile' },
          { key: 'resume', label: 'Resume' }, { key: 'history', label: 'History' }]} />
        <div className="flex gap-2">
          {can('recruiter') && p && <Button variant="secondary" icon={<Plus className="h-4 w-4" />} onClick={() => setApplyOpen(true)}>Match to another job</Button>}
          {can('admin') && <Button variant="danger" icon={<Trash2 className="h-4 w-4" />} onClick={() => setDeleteOpen(true)}>Delete candidate</Button>}
        </div>
      </div>

      {tab === 'assessments' && (data.applications.length === 0 ? <div className="card"><EmptyState title="Not matched to a job yet" message="Match this candidate to an open job to generate an explainable assessment."
        action={can('recruiter') && p && <Button onClick={() => setApplyOpen(true)}>Match to a job</Button>} /></div> : (
        <div className="space-y-6">
          {data.applications.map((a) => (
            <Card key={a.id} title={<span className="flex flex-wrap items-center gap-2"><BriefcaseBusiness className="h-4 w-4 text-slate-400" /><Link className="hover:text-brand-600" to={`/jobs/${a.job_id}`}>{a.job?.title}</Link><StatusBadge status={a.status} /></span>}
              action={<ApplicationActions app={a} approvals={approvals.data?.items} onChange={refresh} />}>
              {a.recommendation_summary && <div className="mb-5 rounded-xl border border-brand-100 bg-brand-50/50 p-4 text-sm text-slate-700"><p className="label !text-brand-600">Decision support summary</p>{a.recommendation_summary}</div>}
              {a.assessment ? <AssessmentPanel a={a.assessment} /> : <p className="text-sm text-slate-500">Assessment in progress…</p>}
              {a.recruiter_notes && <div className="mt-4 rounded-xl bg-slate-50 p-3 text-sm"><p className="label">Recruiter notes</p><p className="whitespace-pre-wrap text-slate-600">{a.recruiter_notes}</p></div>}
            </Card>
          ))}
        </div>
      ))}

      {tab === 'profile' && (!p ? <div className="card"><EmptyState title="Profile not extracted" /></div> : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-6 lg:col-span-2">
            {p.missing_fields.length > 0 && (
              <div className="flex gap-3 rounded-xl border border-amber-200 bg-amber-50/70 p-4 text-sm text-amber-800"><AlertTriangle className="h-5 w-5 shrink-0" />
                <span>Not found in the resume (left blank, never guessed): <b>{p.missing_fields.join(', ')}</b></span></div>)}
            {p.summary && <Card title="Summary"><p className="text-sm leading-relaxed text-slate-700">{p.summary}</p></Card>}
            <Card title="Experience">
              {p.experience.length === 0 ? <p className="text-sm text-slate-400">No employment history found</p> : (
                <ol className="relative space-y-6 border-l border-slate-200 pl-6">
                  {p.experience.map((e, i) => (
                    <li key={i} className="relative">
                      <span className="absolute -left-[31px] top-1 h-3 w-3 rounded-full border-2 border-white bg-brand-500 ring-2 ring-brand-100" />
                      <p className="font-medium text-slate-900">{e.title}{e.company && <span className="text-slate-500"> · {e.company}</span>}</p>
                      <p className="text-xs text-slate-400">{e.period}{e.current && <Badge tone="green" className="ml-2">Current</Badge>}</p>
                      {e.highlights.length > 0 && <ul className="mt-2 list-disc space-y-1 pl-4 text-sm text-slate-600">{e.highlights.map((h, j) => <li key={j}>{h}</li>)}</ul>}
                    </li>
                  ))}
                </ol>
              )}
            </Card>
            <Card title={<span className="flex items-center gap-2"><FolderGit2 className="h-4 w-4 text-slate-400" />Projects</span>}>
              {p.projects.length === 0 ? <p className="text-sm text-slate-400">No projects listed</p> : (
                <div className="grid gap-3 sm:grid-cols-2">{p.projects.map((pr, i) => (
                  <div key={i} className="rounded-xl border border-slate-100 p-4"><p className="font-medium">{pr.name}</p>{pr.description && <p className="mt-1 text-sm text-slate-600">{pr.description}</p>}
                    <div className="mt-2 flex flex-wrap gap-1">{pr.technologies?.map((t) => <SkillChip key={t} name={t} tone="indigo" />)}</div></div>))}</div>
              )}
            </Card>
          </div>
          <div className="space-y-6">
            <Card title="Skills"><div className="flex flex-wrap gap-1.5">{p.skills.map((s) => <SkillChip key={s} name={s} tone="indigo" />)}</div></Card>
            <Card title={<span className="flex items-center gap-2"><GraduationCap className="h-4 w-4 text-slate-400" />Education</span>}>
              {p.education.length === 0 ? <p className="text-sm text-slate-400">Not found</p> : p.education.map((e, i) => (
                <div key={i} className="mb-3 last:mb-0"><p className="text-sm font-medium">{e.degree}</p><p className="text-xs text-slate-500">{e.institution}{e.year && ` · ${e.year}`}</p></div>))}
            </Card>
            <Card title={<span className="flex items-center gap-2"><Award className="h-4 w-4 text-slate-400" />Certifications</span>}>
              {p.certifications.length === 0 ? <p className="text-sm text-slate-400">None listed</p> : <ul className="space-y-1.5 text-sm text-slate-700">{p.certifications.map((c) => <li key={c}>{c}</li>)}</ul>}
            </Card>
            <Card title={<span className="flex items-center gap-2"><Trophy className="h-4 w-4 text-slate-400" />Achievements</span>}>
              {p.achievements.length === 0 ? <p className="text-sm text-slate-400">None listed</p> : <ul className="space-y-1.5 text-sm text-slate-700">{p.achievements.map((c) => <li key={c}>{c}</li>)}</ul>}
            </Card>
          </div>
        </div>
      ))}

      {tab === 'resume' && (data.resumes.length === 0 ? <div className="card"><EmptyState title="No resume on file" /></div> :
        <Card>{<ResumePreview resume={data.resumes.find((r) => r.status === 'extracted') || data.resumes[0]} />}</Card>)}

      {tab === 'history' && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Matching assessment history">
            {data.assessment_history.length === 0 ? <p className="text-sm text-slate-400">No assessments</p> : (
              <ul className="divide-y divide-slate-100">{data.assessment_history.map((m) => (
                <li key={m.id} className="flex items-center justify-between py-2.5 text-sm"><div><p className="font-medium">{m.job_title}</p><p className="text-xs text-slate-400">{fmtDate(m.created_at, true)}</p></div>
                  <div className="flex items-center gap-3"><RecBadge rec={m.recommendation} /><span className="w-8 text-right font-semibold">{Math.round(m.overall_score)}</span></div></li>))}</ul>
            )}
          </Card>
          <Card title="Application history">
            <ul className="divide-y divide-slate-100">{data.applications.map((a) => (
              <li key={a.id} className="flex items-center justify-between py-2.5 text-sm"><div><p className="font-medium">{a.job?.title}</p><p className="text-xs text-slate-400">Applied {fmtDate(a.created_at)}</p></div><StatusBadge status={a.status} /></li>))}</ul>
          </Card>
          <Card title="Interviews">
            {data.interviews.length === 0 ? <p className="text-sm text-slate-400">No interviews</p> : <ul className="space-y-2 text-sm">{data.interviews.map((i) => (
              <li key={i.id} className="flex justify-between rounded-xl border border-slate-100 p-3"><span>{i.job?.title} · {i.interviewer_name}<br /><span className="text-xs text-slate-500">{i.scheduled_start ? fmtSlot({ start: i.scheduled_start, end: i.scheduled_end! }) : `${i.proposed_slots.length} slots proposed`}</span></span><Badge tone={i.status === 'confirmed' ? 'violet' : i.status === 'completed' ? 'green' : 'slate'}>{i.status}</Badge></li>))}</ul>}
          </Card>
          <Card title="Communications">
            {data.communications.length === 0 ? <p className="text-sm text-slate-400">No messages</p> : <ul className="space-y-2 text-sm">{data.communications.map((c) => (
              <li key={c.id} className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 p-3"><div className="min-w-0"><p className="truncate font-medium">{c.subject}</p><p className="text-xs text-slate-500">{COMM_LABELS[c.comm_type]} · {fmtDate(c.created_at)}</p></div>
                <Badge tone={c.status === 'sent' ? 'green' : c.status === 'pending_approval' ? 'amber' : 'slate'}>{c.status.replace('_', ' ')}</Badge></li>))}</ul>}
          </Card>
        </div>
      )}

      <Modal open={deleteOpen} onClose={() => setDeleteOpen(false)} title="Delete candidate permanently?"
        footer={<><Button variant="secondary" onClick={() => setDeleteOpen(false)}>Cancel</Button><Button variant="danger" loading={busy} onClick={remove}>Delete permanently</Button></>}>
        <p className="text-sm text-slate-600">This removes <b>{data.full_name}</b>, their resume files, extracted profile, applications, assessments, interviews and emails. Use it to honour a data-removal request. This cannot be undone.</p>
      </Modal>
      <Modal open={applyOpen} onClose={() => setApplyOpen(false)} title="Match candidate to a job"
        footer={<><Button variant="secondary" onClick={() => setApplyOpen(false)}>Cancel</Button><Button loading={busy} disabled={!applyJob} onClick={apply}>Run matching</Button></>}>
        <Field label="Open job"><select className="input" value={applyJob} onChange={(e) => setApplyJob(e.target.value)}>
          <option value="">Select a job…</option>{jobs.data?.items.filter((j) => !appliedIds.has(j.id)).map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}</select></Field>
        <p className="mt-3 text-xs text-slate-500">Runs the Job Analysis → Candidate Matching → Decision Support agents through LangGraph. The result goes to your review queue.</p>
      </Modal>
    </>
  );
}
