import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Archive, BriefcaseBusiness, MapPin, Pencil, Plus, RotateCcw, Search, Users } from 'lucide-react';
import { api, errMsg, useApi } from '../lib/api';
import { useAuth } from '../lib/auth';
import { fmtDate } from '../lib/format';
import type { Job, Paged } from '../lib/types';
import { Badge, Button, EmptyState, ErrorState, Field, Modal, PageHeader, SkeletonRows, SkillChip, Tabs, useToast } from '../components/ui';

const EMPTY = { title: '', department: '', location: '', employment_type: 'Full-time', description: '', required_skills: '', preferred_skills: '', min_experience_years: 0, education_requirement: '' };

export function JobForm({ open, onClose, job, onSaved }: { open: boolean; onClose: () => void; job?: Job | null; onSaved: (j: Job) => void }) {
  const toast = useToast();
  const [f, setF] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    setErr(null);
    setF(job ? { ...job, department: job.department || '', location: job.location || '', education_requirement: job.education_requirement || '',
      required_skills: job.required_skills.join(', '), preferred_skills: job.preferred_skills.join(', ') } : EMPTY);
  }, [job, open]);
  const split = (s: string) => s.split(',').map((x) => x.trim()).filter(Boolean);
  const save = async () => {
    setBusy(true);
    setErr(null);
    const body = { ...f, department: f.department || null, location: f.location || null, education_requirement: f.education_requirement || null,
      required_skills: split(f.required_skills), preferred_skills: split(f.preferred_skills), min_experience_years: Number(f.min_experience_years) };
    try {
      const r = job ? await api.put(`/jobs/${job.id}`, body) : await api.post('/jobs', body);
      toast('success', job ? 'Job updated and re-analysed' : 'Job created — Job Analysis Agent extracted its criteria');
      onSaved(r.data);
      onClose();
    } catch (e) { setErr(errMsg(e)); } finally { setBusy(false); }
  };
  const set = (k: keyof typeof EMPTY) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  return (
    <Modal open={open} onClose={onClose} title={job ? 'Edit job' : 'Create job opening'} wide
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button loading={busy} onClick={save}>{job ? 'Save changes' : 'Create job'}</Button></>}>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2"><Field label="Job title"><input className="input" value={f.title} onChange={set('title')} placeholder="e.g. Senior Backend Engineer" /></Field></div>
        <Field label="Department"><input className="input" value={f.department} onChange={set('department')} /></Field>
        <Field label="Location"><input className="input" value={f.location} onChange={set('location')} /></Field>
        <Field label="Employment type"><select className="input" value={f.employment_type} onChange={set('employment_type')}>{['Full-time', 'Part-time', 'Contract', 'Internship'].map((x) => <option key={x}>{x}</option>)}</select></Field>
        <Field label="Minimum experience (years)"><input className="input" type="number" min={0} max={50} step={0.5} value={f.min_experience_years} onChange={set('min_experience_years')} /></Field>
        <div className="sm:col-span-2"><Field label="Required skills" hint="Comma separated. The Job Analysis Agent also extracts skills from the description."><input className="input" value={f.required_skills} onChange={set('required_skills')} placeholder="React, TypeScript, PostgreSQL" /></Field></div>
        <div className="sm:col-span-2"><Field label="Preferred skills"><input className="input" value={f.preferred_skills} onChange={set('preferred_skills')} placeholder="Docker, AWS" /></Field></div>
        <div className="sm:col-span-2"><Field label="Education requirement"><input className="input" value={f.education_requirement} onChange={set('education_requirement')} placeholder="Bachelor's degree in Computer Science" /></Field></div>
        <div className="sm:col-span-2"><Field label="Job description" hint="Use headings like 'Responsibilities:', 'Requirements:' and 'Nice to have:' for best analysis."><textarea className="input min-h-48 font-mono text-[13px]" value={f.description} onChange={set('description')} /></Field></div>
      </div>
      {err && <p role="alert" className="mt-4 rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">{err}</p>}
    </Modal>
  );
}

export default function Jobs() {
  const { can } = useAuth();
  const toast = useToast();
  const nav = useNavigate();
  const [status, setStatus] = useState<'open' | 'archived'>('open');
  const [q, setQ] = useState('');
  const [form, setForm] = useState<{ open: boolean; job?: Job | null }>({ open: false });
  const { data, loading, error, reload } = useApi<Paged<Job>>(`/jobs?status=${status}&q=${encodeURIComponent(q)}`, [status, q]);

  const toggle = async (j: Job) => {
    try {
      await api.post(`/jobs/${j.id}/${j.status === 'open' ? 'archive' : 'reopen'}`);
      toast('success', j.status === 'open' ? 'Job archived' : 'Job reopened');
      reload();
    } catch (e) { toast('error', errMsg(e)); }
  };

  return (
    <>
      <PageHeader title="Jobs" subtitle="Define openings — the Job Analysis Agent turns each description into structured criteria"
        actions={can('recruiter') && <Button icon={<Plus className="h-4 w-4" />} onClick={() => setForm({ open: true, job: null })}>New job</Button>} />
      <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Tabs tabs={[{ key: 'open', label: 'Open' }, { key: 'archived', label: 'Archived' }]} value={status} onChange={setStatus} />
        <div className="relative sm:w-72"><Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" /><input className="input pl-9" placeholder="Search jobs" value={q} onChange={(e) => setQ(e.target.value)} /></div>
      </div>
      {error ? <ErrorState message={error} onRetry={reload} /> : loading ? <SkeletonRows rows={4} /> : !data?.items.length ? (
        <div className="card"><EmptyState icon={<BriefcaseBusiness className="h-7 w-7" />} title={status === 'open' ? 'No open jobs' : 'No archived jobs'} message="Create a job opening to start screening candidates."
          action={can('recruiter') && status === 'open' && <Button icon={<Plus className="h-4 w-4" />} onClick={() => setForm({ open: true, job: null })}>Create job</Button>} /></div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {data.items.map((j) => (
            <div key={j.id} className="card hover-lift flex flex-col p-5">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <Link to={`/jobs/${j.id}`} className="text-base font-semibold text-slate-900 hover:text-brand-600">{j.title}</Link>
                  <p className="mt-1 flex flex-wrap items-center gap-x-3 text-xs text-slate-500">
                    <span>{j.department}</span>{j.location && <span className="inline-flex items-center gap-1"><MapPin className="h-3 w-3" />{j.location}</span>}<span>{j.employment_type}</span>
                  </p>
                </div>
                <Badge tone={j.status === 'open' ? 'green' : 'slate'}>{j.status === 'open' ? 'Open' : 'Archived'}</Badge>
              </div>
              <div className="mt-4 flex flex-wrap gap-1.5">{j.required_skills.slice(0, 6).map((s) => <SkillChip key={s} name={s} tone="indigo" />)}</div>
              <div className="mt-4 grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-3 text-center">
                <div><p className="text-lg font-semibold">{j.applicant_count}</p><p className="text-[11px] text-slate-500">Applicants</p></div>
                <div><p className="text-lg font-semibold text-emerald-600">{j.shortlisted_count}</p><p className="text-[11px] text-slate-500">Shortlisted</p></div>
                <div><p className="text-lg font-semibold text-amber-600">{j.pending_review_count}</p><p className="text-[11px] text-slate-500">To review</p></div>
              </div>
              <div className="mt-4 flex items-center justify-between">
                <span className="text-xs text-slate-400">Min {j.min_experience_years} yrs · created {fmtDate(j.created_at)}</span>
                <div className="flex gap-1.5">
                  <Button variant="ghost" size="sm" icon={<Users className="h-3.5 w-3.5" />} onClick={() => nav(`/jobs/${j.id}`)}>View</Button>
                  {can('recruiter') && <Button variant="ghost" size="sm" icon={<Pencil className="h-3.5 w-3.5" />} onClick={() => setForm({ open: true, job: j })}>Edit</Button>}
                  {can('recruiter') && <Button variant="ghost" size="sm" icon={j.status === 'open' ? <Archive className="h-3.5 w-3.5" /> : <RotateCcw className="h-3.5 w-3.5" />} onClick={() => toggle(j)}>{j.status === 'open' ? 'Archive' : 'Reopen'}</Button>}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
      <JobForm open={form.open} job={form.job} onClose={() => setForm({ open: false })} onSaved={(j) => { reload(); if (!form.job) nav(`/jobs/${j.id}`); }} />
    </>
  );
}
