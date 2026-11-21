import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { BellRing, CalendarClock, CalendarPlus, Check, ChevronLeft, ChevronRight, RefreshCcw, Video, X } from 'lucide-react';
import { api, errMsg, useApi } from '../lib/api';
import { useAuth } from '../lib/auth';
import { fmtSlot } from '../lib/format';
import type { Application, Interview, Paged } from '../lib/types';
import { ScheduleModal } from '../components/Assessment';
import { Avatar, Badge, Button, Card, cx, EmptyState, ErrorState, Field, Modal, PageHeader, SkeletonRows, Tabs, useToast } from '../components/ui';

function MonthCalendar({ interviews }: { interviews: Interview[] }) {
  const [cursor, setCursor] = useState(() => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), 1); });
  const days = useMemo(() => {
    const start = new Date(cursor);
    start.setDate(1 - ((start.getDay() + 6) % 7));
    return Array.from({ length: 42 }).map((_, i) => { const d = new Date(start); d.setDate(start.getDate() + i); return d; });
  }, [cursor]);
  const byDay = new Map<string, Interview[]>();
  interviews.filter((i) => i.scheduled_start && i.status !== 'cancelled').forEach((i) => {
    const k = new Date(i.scheduled_start!).toDateString();
    byDay.set(k, [...(byDay.get(k) || []), i]);
  });
  const today = new Date().toDateString();
  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <p className="font-semibold">{cursor.toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}</p>
        <div className="flex gap-1">
          <button aria-label="Previous month" className="rounded-lg p-1.5 hover:bg-slate-100" onClick={() => setCursor(new Date(cursor.getFullYear(), cursor.getMonth() - 1, 1))}><ChevronLeft className="h-4 w-4" /></button>
          <button aria-label="Next month" className="rounded-lg p-1.5 hover:bg-slate-100" onClick={() => setCursor(new Date(cursor.getFullYear(), cursor.getMonth() + 1, 1))}><ChevronRight className="h-4 w-4" /></button>
        </div>
      </div>
      <div className="grid grid-cols-7 gap-1 text-center text-[11px] font-semibold uppercase text-slate-400">{['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((d) => <div key={d} className="py-1">{d}</div>)}</div>
      <div className="grid grid-cols-7 gap-1">
        {days.map((d) => {
          const list = byDay.get(d.toDateString()) || [];
          return (
            <div key={d.toISOString()} title={list.map((i) => `${i.candidate?.full_name} (${i.job?.title})`).join('\n')}
              className={cx('min-h-16 rounded-lg border p-1 text-left text-xs', d.getMonth() === cursor.getMonth() ? 'border-slate-100 bg-white' : 'border-transparent bg-slate-50 text-slate-300',
                d.toDateString() === today && 'ring-2 ring-brand-400')}>
              <span className="font-medium">{d.getDate()}</span>
              {list.slice(0, 2).map((i) => <div key={i.id} className={cx('mt-0.5 truncate rounded px-1 py-0.5 text-[10px] font-medium', i.status === 'completed' ? 'bg-emerald-50 text-emerald-700' : 'bg-violet-100 text-violet-700')}>{new Date(i.scheduled_start!).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })} {i.candidate?.full_name.split(' ')[0]}</div>)}
              {list.length > 2 && <div className="text-[10px] text-slate-400">+{list.length - 2}</div>}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default function Interviews() {
  const { can } = useAuth();
  const toast = useToast();
  const { data, loading, error, reload } = useApi<{ items: Interview[] }>('/interviews');
  const shortlisted = useApi<Paged<Application>>('/applications?status=shortlisted&page_size=100');
  const [tab, setTab] = useState<'proposed' | 'confirmed' | 'past'>('proposed');
  const [busy, setBusy] = useState<string | null>(null);
  const [scheduleFor, setScheduleFor] = useState<number | null>(null);
  const [pick, setPick] = useState('');
  const [complete, setComplete] = useState<Interview | null>(null);
  const [feedback, setFeedback] = useState('');
  const all = data?.items || [];
  const lists = {
    proposed: all.filter((i) => i.status === 'proposed'),
    confirmed: all.filter((i) => i.status === 'confirmed'),
    past: all.filter((i) => i.status === 'completed' || i.status === 'cancelled'),
  };

  const act = async (key: string, fn: () => Promise<unknown>, msg: string) => {
    setBusy(key);
    try { await fn(); toast('success', msg); reload(true); shortlisted.reload(true); } catch (e) { toast('error', errMsg(e)); } finally { setBusy(null); }
  };

  return (
    <>
      <PageHeader title="Interviews" subtitle="The Interview Scheduling Agent proposes conflict-free slots — you confirm before anything is booked."
        actions={can('recruiter') && <div className="flex gap-2">
          <select aria-label="Shortlisted candidate" className="input !w-64" value={pick} onChange={(e) => setPick(e.target.value)}>
            <option value="">Shortlisted candidate…</option>{shortlisted.data?.items.map((a) => <option key={a.id} value={a.id}>{a.candidate?.full_name} — {a.job?.title}</option>)}
          </select>
          <Button icon={<CalendarPlus className="h-4 w-4" />} disabled={!pick} onClick={() => setScheduleFor(Number(pick))}>Schedule</Button>
        </div>} />
      {error ? <ErrorState message={error} onRetry={reload} /> : (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="lg:col-span-3">
            <div className="mb-4"><Tabs value={tab} onChange={setTab} tabs={[
              { key: 'proposed', label: `Awaiting confirmation (${lists.proposed.length})` }, { key: 'confirmed', label: `Upcoming (${lists.confirmed.length})` }, { key: 'past', label: `Past (${lists.past.length})` }]} /></div>
            {loading ? <SkeletonRows rows={4} /> : lists[tab].length === 0 ? <div className="card"><EmptyState icon={<CalendarClock className="h-7 w-7" />} title="Nothing here" message={tab === 'proposed' ? 'Shortlist a candidate and request slots to begin.' : undefined} /></div> : (
              <div className="space-y-4">
                {lists[tab].map((i) => (
                  <div key={i.id} className="card p-5">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="flex items-center gap-3"><Avatar name={i.candidate?.full_name} />
                        <div><Link to={`/candidates/${i.candidate?.id}`} className="font-semibold hover:text-brand-600">{i.candidate?.full_name}</Link><p className="text-xs text-slate-500">{i.job?.title} · {i.duration_minutes} min · {i.mode} · with {i.interviewer_name}</p></div></div>
                      <Badge tone={i.status === 'confirmed' ? 'violet' : i.status === 'completed' ? 'green' : i.status === 'proposed' ? 'amber' : 'slate'}>{i.status === 'proposed' ? 'Awaiting confirmation' : i.status}</Badge>
                    </div>
                    {i.status === 'proposed' && (
                      <div className="mt-4">
                        <p className="label">Proposed slots — choose one to confirm</p>
                        <div className="grid gap-2 sm:grid-cols-3">
                          {i.proposed_slots.map((s, idx) => (
                            <button key={idx} disabled={!can('recruiter') || !!busy} onClick={() => act(`c${i.id}`, () => api.post(`/interviews/${i.id}/confirm`, { slot_index: idx }), 'Interview confirmed — invitation drafted for approval')}
                              className="rounded-xl border border-slate-200 p-3 text-left text-sm transition hover:border-brand-400 hover:bg-brand-50 disabled:opacity-50">
                              <p className="font-medium text-slate-800">{fmtSlot(s)}</p><p className="mt-1 inline-flex items-center gap-1 text-xs text-brand-600"><Check className="h-3 w-3" />Confirm</p>
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                    {i.scheduled_start && <p className="mt-3 inline-flex items-center gap-2 rounded-lg bg-violet-50 px-3 py-1.5 text-sm font-medium text-violet-700"><Video className="h-4 w-4" />{fmtSlot({ start: i.scheduled_start, end: i.scheduled_end! })}{i.location && ` · ${i.location}`}</p>}
                    {i.feedback && <p className="mt-3 rounded-xl bg-slate-50 p-3 text-sm text-slate-600"><b>Feedback:</b> {i.feedback}</p>}
                    {can('recruiter') && ['proposed', 'confirmed'].includes(i.status) && (
                      <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-4">
                        {i.status === 'confirmed' && <Button size="sm" variant="success" icon={<Check className="h-3.5 w-3.5" />} onClick={() => { setComplete(i); setFeedback(''); }}>Mark completed</Button>}
                        {i.status === 'confirmed' && <Button size="sm" variant="secondary" icon={<BellRing className="h-3.5 w-3.5" />} loading={busy === `r${i.id}`}
                          onClick={() => act(`r${i.id}`, () => api.post('/communications/generate', { application_id: i.application_id, comm_type: 'interview_reminder' }), 'Reminder drafted — approve it in Communications')}>Draft reminder</Button>}
                        <Button size="sm" variant="secondary" icon={<RefreshCcw className="h-3.5 w-3.5" />} loading={busy === `s${i.id}`} onClick={() => act(`s${i.id}`, () => api.post(`/interviews/${i.id}/reschedule`), 'New slots proposed')}>Propose new slots</Button>
                        <Button size="sm" variant="danger" icon={<X className="h-3.5 w-3.5" />} loading={busy === `x${i.id}`} onClick={() => act(`x${i.id}`, () => api.post(`/interviews/${i.id}/cancel`), 'Interview cancelled')}>Cancel</Button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
          <Card title="Interview calendar" className="lg:col-span-2">{loading ? <SkeletonRows rows={5} /> : <MonthCalendar interviews={all} />}</Card>
        </div>
      )}
      {scheduleFor && <ScheduleModal open onClose={() => { setScheduleFor(null); setPick(''); }} applicationId={scheduleFor} onDone={() => { reload(true); setTab('proposed'); }} />}
      <Modal open={!!complete} onClose={() => setComplete(null)} title="Complete interview"
        footer={<><Button variant="secondary" onClick={() => setComplete(null)}>Cancel</Button>
          <Button loading={busy === 'done'} onClick={() => complete && act('done', () => api.post(`/interviews/${complete.id}/complete`, { feedback: feedback || null }), 'Interview marked completed').then(() => setComplete(null))}>Save</Button></>}>
        <Field label="Interviewer feedback"><textarea className="input min-h-28" value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="Strengths, concerns, recommendation…" /></Field>
      </Modal>
    </>
  );
}
