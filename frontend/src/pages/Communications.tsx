import { useEffect, useState } from 'react';
import { Download, FileText, Mail, PenLine, Send, Trash2 } from 'lucide-react';
import { api, downloadFile, errMsg, useApi } from '../lib/api';
import { useAuth } from '../lib/auth';
import { COMM_LABELS, fmtDate, timeAgo } from '../lib/format';
import type { Application, Communication, Paged } from '../lib/types';
import { Badge, Button, Card, cx, EmptyState, ErrorState, Field, Modal, PageHeader, SkeletonRows, Tabs, useToast } from '../components/ui';

const STATUS_TONE: Record<string, any> = { pending_approval: 'amber', sent: 'green', discarded: 'slate', failed: 'rose', draft: 'slate' };
const STATUS_TEXT: Record<string, string> = { pending_approval: 'Awaiting approval', sent: 'Sent', discarded: 'Discarded', failed: 'Failed', draft: 'Draft' };

export default function Communications() {
  const { can } = useAuth();
  const toast = useToast();
  const [tab, setTab] = useState<'pending_approval' | 'sent' | 'all'>('pending_approval');
  const { data, loading, error, reload } = useApi<Paged<Communication>>(`/communications?page_size=100${tab !== 'all' ? `&status=${tab}` : ''}`, [tab]);
  const templates = useApi<{ items: { type: string; name: string; description: string }[] }>('/communications/templates');
  const apps = useApi<Paged<Application>>('/applications?page_size=200');
  const [sel, setSel] = useState<Communication | null>(null);
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [gen, setGen] = useState<{ open: boolean; type: string; app: string }>({ open: false, type: 'follow_up', app: '' });

  useEffect(() => {
    const first = data?.items.find((c) => c.id === sel?.id) || data?.items[0] || null;
    setSel(first);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data]);
  useEffect(() => { setSubject(sel?.subject || ''); setBody(sel?.body || ''); }, [sel?.id, sel?.subject, sel?.body]);

  const decide = async (approve: boolean) => {
    if (!sel?.approval_id) return;
    setBusy(approve ? 'send' : 'discard');
    try {
      await api.post(`/approvals/${sel.approval_id}/decision`, { approve, subject, body });
      toast('success', approve ? 'Approved — delivered to the outbox' : 'Draft discarded');
      reload(true);
    } catch (e) { toast('error', errMsg(e)); } finally { setBusy(null); }
  };
  const saveDraft = async () => {
    if (!sel) return;
    setBusy('save');
    try { await api.patch(`/communications/${sel.id}`, { subject, body }); toast('success', 'Draft saved'); reload(true); } catch (e) { toast('error', errMsg(e)); } finally { setBusy(null); }
  };
  const generate = async () => {
    setBusy('gen');
    try {
      await api.post('/communications/generate', { application_id: Number(gen.app), comm_type: gen.type });
      toast('success', 'Communication Agent drafted the message');
      setGen({ ...gen, open: false });
      setTab('pending_approval');
      reload(true);
    } catch (e) { toast('error', errMsg(e)); } finally { setBusy(null); }
  };
  const editable = sel?.status === 'pending_approval' && can('recruiter');

  return (
    <>
      <PageHeader title="Communication centre" subtitle="Every candidate email is drafted by the Communication Agent and sent only after recruiter approval."
        actions={can('recruiter') && <Button icon={<PenLine className="h-4 w-4" />} onClick={() => setGen({ ...gen, open: true })}>New message</Button>} />
      <div className="mb-5"><Tabs value={tab} onChange={setTab} tabs={[{ key: 'pending_approval', label: 'Awaiting approval' }, { key: 'sent', label: 'Sent' }, { key: 'all', label: 'All history' }]} /></div>
      {error ? <ErrorState message={error} onRetry={reload} /> : (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="card overflow-hidden lg:col-span-2">
            {loading ? <div className="p-4"><SkeletonRows rows={6} /></div> : !data?.items.length ? <EmptyState icon={<Mail className="h-7 w-7" />} title={tab === 'pending_approval' ? 'No drafts awaiting approval' : 'No messages'} /> : (
              <ul className="scroll-thin max-h-[72vh] divide-y divide-slate-100 overflow-y-auto">
                {data.items.map((c) => (
                  <li key={c.id}><button onClick={() => setSel(c)} className={cx('block w-full px-4 py-3.5 text-left transition', sel?.id === c.id ? 'bg-brand-50/60' : 'hover:bg-slate-50')}>
                    <div className="flex items-center justify-between gap-2"><p className="truncate text-sm font-medium">{c.candidate_name}</p><span className="shrink-0 text-[11px] text-slate-400">{timeAgo(c.created_at)}</span></div>
                    <p className="truncate text-sm text-slate-600">{c.subject}</p>
                    <div className="mt-1.5 flex gap-2"><Badge tone={STATUS_TONE[c.status]}>{STATUS_TEXT[c.status] || c.status}</Badge><Badge>{COMM_LABELS[c.comm_type] || c.comm_type}</Badge></div>
                  </button></li>
                ))}
              </ul>
            )}
          </div>
          <div className="space-y-6 lg:col-span-3">
            {sel ? (
              <Card title={<span className="flex items-center gap-2">{COMM_LABELS[sel.comm_type]}<Badge tone={STATUS_TONE[sel.status]}>{STATUS_TEXT[sel.status]}</Badge></span>}
                action={sel.status === 'sent' && <Button variant="secondary" size="sm" icon={<Download className="h-3.5 w-3.5" />} onClick={() => downloadFile(`/communications/${sel.id}/eml`, `communication-${sel.id}.eml`)}>Download .eml</Button>}>
                <div className="mb-4 grid grid-cols-2 gap-3 text-sm">
                  <div><p className="label">To</p><p>{sel.candidate_name} &lt;{sel.recipient || 'no email on file'}&gt;</p></div>
                  <div><p className="label">{sel.status === 'sent' ? 'Sent' : 'Drafted'}</p><p>{fmtDate(sel.sent_at || sel.created_at, true)}{sel.status === 'sent' && ' · local outbox'}</p></div>
                </div>
                <div className="space-y-4">
                  <Field label="Subject"><input className="input" value={subject} disabled={!editable} onChange={(e) => setSubject(e.target.value)} /></Field>
                  <Field label="Message"><textarea className="input min-h-72 leading-relaxed" value={body} disabled={!editable} onChange={(e) => setBody(e.target.value)} /></Field>
                </div>
                {sel.error && <p className="mt-3 text-sm text-rose-600">{sel.error}</p>}
                {editable && (
                  <div className="mt-5 flex flex-wrap justify-end gap-2">
                    <Button variant="danger" icon={<Trash2 className="h-4 w-4" />} loading={busy === 'discard'} onClick={() => decide(false)}>Discard</Button>
                    <Button variant="secondary" loading={busy === 'save'} onClick={saveDraft}>Save draft</Button>
                    <Button variant="success" icon={<Send className="h-4 w-4" />} loading={busy === 'send'} onClick={() => decide(true)}>Approve & send</Button>
                  </div>
                )}
              </Card>
            ) : <div className="card"><EmptyState title="Select a message" /></div>}
            <Card title="Email templates">
              <div className="grid gap-3 sm:grid-cols-2">
                {templates.data?.items.map((t) => (
                  <button key={t.type} disabled={!can('recruiter')} onClick={() => setGen({ open: true, type: t.type, app: '' })} className="flex gap-3 rounded-xl border border-slate-100 p-3 text-left transition hover:border-brand-200 hover:bg-brand-50/40">
                    <FileText className="h-5 w-5 shrink-0 text-brand-500" /><div><p className="text-sm font-medium">{t.name}</p><p className="text-xs text-slate-500">{t.description}</p></div>
                  </button>
                ))}
              </div>
            </Card>
          </div>
        </div>
      )}
      <Modal open={gen.open} onClose={() => setGen({ ...gen, open: false })} title="Draft a new message"
        footer={<><Button variant="secondary" onClick={() => setGen({ ...gen, open: false })}>Cancel</Button><Button loading={busy === 'gen'} disabled={!gen.app} onClick={generate}>Generate draft</Button></>}>
        <div className="space-y-4">
          <Field label="Template"><select className="input" value={gen.type} onChange={(e) => setGen({ ...gen, type: e.target.value })}>
            {Object.entries(COMM_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
          <Field label="Application"><select className="input" value={gen.app} onChange={(e) => setGen({ ...gen, app: e.target.value })}>
            <option value="">Select candidate & job…</option>{apps.data?.items.map((a) => <option key={a.id} value={a.id}>{a.candidate?.full_name} — {a.job?.title}</option>)}</select></Field>
          <p className="text-xs text-slate-500">Invitations and reminders require a confirmed interview. The draft waits for your approval before delivery.</p>
        </div>
      </Modal>
    </>
  );
}
