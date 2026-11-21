import { useState } from 'react';
import { AlertCircle, CalendarPlus, Check, CheckCircle2, FileSearch, Quote, X, XCircle } from 'lucide-react';
import { api, errMsg } from '../lib/api';
import { useAuth } from '../lib/auth';
import { PIPELINE_STATUSES, REC_SHORT, REC_TONE, STATUS_LABELS } from '../lib/format';
import type { Application, Approval, Assessment } from '../lib/types';
import { Badge, Bar, Button, Field, Modal, ScoreRing, SkillChip, useToast } from './ui';

export function RecBadge({ rec }: { rec?: string | null }) {
  if (!rec) return null;
  return <Badge tone={REC_TONE[rec] || 'slate'}>{REC_SHORT[rec] || rec}</Badge>;
}

export function AssessmentPanel({ a, compact }: { a: Assessment; compact?: boolean }) {
  return (
    <div className="space-y-5">
      <div className="flex items-center gap-5">
        <ScoreRing score={a.overall_score} size={compact ? 64 : 84} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <RecBadge rec={a.recommendation} />
            <span className="text-xs text-slate-400">Decision support only — recruiter decides</span>
          </div>
          <p className="mt-2 text-sm font-medium text-slate-800">{a.recommendation_label}</p>
        </div>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Bar label={`Required skills (${Math.round((a.scoring_weights.required_skills ?? 0.5) * 100)}% weight)`} value={a.required_coverage} color="bg-brand-500" />
        <Bar label={`Preferred skills (${Math.round((a.scoring_weights.preferred_skills ?? 0.15) * 100)}% weight)`} value={a.preferred_coverage} color="bg-violet-500" />
        <Bar label={`Experience (${Math.round((a.scoring_weights.experience ?? 0.25) * 100)}% weight)`} value={a.experience_alignment} color="bg-emerald-500" />
        <Bar label={`Education (${Math.round((a.scoring_weights.education ?? 0.1) * 100)}% weight)`} value={a.education_alignment} color="bg-sky-500" />
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <p className="label flex items-center gap-1.5"><CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />Matching skills</p>
          <div className="flex flex-wrap gap-1.5">
            {[...a.matched_required, ...a.matched_preferred].map((s) => <SkillChip key={s} name={s} tone="green" />)}
            {a.matched_required.length + a.matched_preferred.length === 0 && <span className="text-sm text-slate-400">None found</span>}
          </div>
        </div>
        <div>
          <p className="label flex items-center gap-1.5"><XCircle className="h-3.5 w-3.5 text-rose-500" />Missing skills</p>
          <div className="flex flex-wrap gap-1.5">
            {a.missing_required.map((s) => <SkillChip key={s} name={`${s} · required`} tone="rose" />)}
            {a.missing_preferred.map((s) => <SkillChip key={s} name={s} />)}
            {a.missing_required.length + a.missing_preferred.length === 0 && <span className="text-sm text-slate-400">No gaps</span>}
          </div>
        </div>
      </div>
      <div className="rounded-xl bg-slate-50 p-4">
        <p className="label">Explanation</p>
        <p className="text-sm leading-relaxed text-slate-700">{a.explanation}</p>
      </div>
      {a.uncertainties.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
          <p className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-amber-700"><AlertCircle className="h-3.5 w-3.5" />Uncertainty — please verify</p>
          <ul className="list-disc space-y-1 pl-5 text-sm text-amber-800">{a.uncertainties.map((u) => <li key={u}>{u}</li>)}</ul>
        </div>
      )}
      {!compact && a.evidence.length > 0 && (
        <div>
          <p className="label flex items-center gap-1.5"><FileSearch className="h-3.5 w-3.5" />Supporting resume evidence</p>
          <ul className="space-y-2">
            {a.evidence.filter((e) => e.excerpt).slice(0, 8).map((e, i) => (
              <li key={i} className="flex gap-3 rounded-xl border border-slate-100 p-3 text-sm">
                <Quote className="mt-0.5 h-4 w-4 shrink-0 text-brand-300" />
                <div><span className="font-medium text-slate-800">{e.skill}</span><span className="ml-2 text-xs text-slate-400">{e.type}</span>
                  <p className="mt-0.5 text-slate-600">“{e.excerpt}”</p></div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

/** Recruiter actions for one application: shortlist approval, interview scheduling, status change. */
export function ApplicationActions({ app, approvals, onChange }: { app: Application; approvals?: Approval[]; onChange: () => void }) {
  const { can } = useAuth();
  const toast = useToast();
  const [busy, setBusy] = useState<string | null>(null);
  const [schedOpen, setSchedOpen] = useState(false);
  const [declineOpen, setDeclineOpen] = useState(false);
  const [comment, setComment] = useState('');
  const pending = approvals?.find((x) => x.application_id === app.id && x.approval_type === 'shortlist' && x.status === 'pending');
  if (!can('recruiter')) return <p className="text-xs text-slate-400">Read-only access</p>;

  const decide = async (approve: boolean) => {
    if (!pending) return;
    setBusy(approve ? 'approve' : 'decline');
    try {
      await api.post(`/approvals/${pending.id}/decision`, { approve, comment: comment || undefined });
      toast('success', approve ? 'Candidate shortlisted' : 'Recorded — candidate remains in review');
      setDeclineOpen(false);
      onChange();
    } catch (e) { toast('error', errMsg(e)); } finally { setBusy(null); }
  };

  const setStatus = async (status: string) => {
    setBusy('status');
    try {
      await api.patch(`/applications/${app.id}/status`, { status });
      toast('success', `Moved to ${STATUS_LABELS[status]}`);
      onChange();
    } catch (e) { toast('error', errMsg(e)); } finally { setBusy(null); }
  };

  const canSchedule = ['shortlisted', 'interview_scheduled', 'interview_completed'].includes(app.status);
  return (
    <div className="flex flex-wrap items-center gap-2">
      {pending && (
        <>
          <Button variant="success" size="sm" icon={<Check className="h-3.5 w-3.5" />} loading={busy === 'approve'} onClick={() => decide(true)}>Approve shortlist</Button>
          <Button variant="secondary" size="sm" icon={<X className="h-3.5 w-3.5" />} onClick={() => setDeclineOpen(true)}>Not now</Button>
        </>
      )}
      {canSchedule && <Button size="sm" icon={<CalendarPlus className="h-3.5 w-3.5" />} onClick={() => setSchedOpen(true)}>Schedule interview</Button>}
      <select aria-label="Change status" className="input !w-auto !py-1.5 text-xs" value={app.status} disabled={busy === 'status'} onChange={(e) => setStatus(e.target.value)}>
        {PIPELINE_STATUSES.map((s) => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
      </select>
      <ScheduleModal open={schedOpen} onClose={() => setSchedOpen(false)} applicationId={app.id} onDone={onChange} />
      <Modal open={declineOpen} onClose={() => setDeclineOpen(false)} title="Keep candidate in review"
        footer={<><Button variant="secondary" onClick={() => setDeclineOpen(false)}>Cancel</Button><Button loading={busy === 'decline'} onClick={() => decide(false)}>Save decision</Button></>}>
        <p className="mb-3 text-sm text-slate-600">HireFlow never rejects candidates automatically. The candidate stays in your review queue with your note attached.</p>
        <Field label="Note (optional)"><textarea className="input min-h-24" value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Reason, e.g. revisit after hiring manager feedback" /></Field>
      </Modal>
    </div>
  );
}

export function ScheduleModal({ open, onClose, applicationId, onDone }: { open: boolean; onClose: () => void; applicationId: number; onDone: () => void }) {
  const toast = useToast();
  const { user } = useAuth();
  const [form, setForm] = useState({ interviewer_name: user?.full_name || '', interviewer_email: user?.email || '', duration_minutes: 45, mode: 'video', location: '', notes: '' });
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    setBusy(true);
    try {
      const r = await api.post(`/applications/${applicationId}/interviews`, { ...form, location: form.location || null, notes: form.notes || null, interviewer_email: form.interviewer_email || null });
      toast('success', `Scheduling agent proposed ${r.data.proposed_slots.length} slots — confirm one in Interviews`);
      onClose();
      onDone();
    } catch (e) { toast('error', errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open={open} onClose={onClose} title="Request interview slots"
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button loading={busy} onClick={submit}>Find available slots</Button></>}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Interviewer"><input className="input" value={form.interviewer_name} onChange={(e) => setForm({ ...form, interviewer_name: e.target.value })} /></Field>
        <Field label="Interviewer email"><input className="input" type="email" value={form.interviewer_email} onChange={(e) => setForm({ ...form, interviewer_email: e.target.value })} /></Field>
        <Field label="Duration">
          <select className="input" value={form.duration_minutes} onChange={(e) => setForm({ ...form, duration_minutes: Number(e.target.value) })}>
            {[30, 45, 60, 90].map((d) => <option key={d} value={d}>{d} minutes</option>)}
          </select>
        </Field>
        <Field label="Format">
          <select className="input" value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value })}>
            <option value="video">Video call</option><option value="onsite">On-site</option><option value="phone">Phone</option>
          </select>
        </Field>
        <div className="sm:col-span-2"><Field label="Location / meeting link"><input className="input" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} placeholder="Optional" /></Field></div>
        <div className="sm:col-span-2"><Field label="Notes"><textarea className="input" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} placeholder="Optional" /></Field></div>
      </div>
      <p className="mt-4 text-xs text-slate-500">The Interview Scheduling Agent checks the interviewer's and candidate's existing interviews and proposes three conflict-free slots. Nothing is booked until you confirm.</p>
    </Modal>
  );
}
