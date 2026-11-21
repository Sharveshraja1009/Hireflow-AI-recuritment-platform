import { useEffect, useState } from 'react';
import { Building2, CheckCircle2, Circle, Database, KeyRound, RotateCcw, ShieldCheck, UserPlus } from 'lucide-react';
import { api, errMsg, useApi } from '../lib/api';
import { useAuth } from '../lib/auth';
import { fmtDate, timeAgo } from '../lib/format';
import type { User } from '../lib/types';
import { Badge, Button, Card, ErrorState, Field, Modal, PageHeader, SkeletonRows, Tabs, useToast } from '../components/ui';

interface S {
  organization: { name: string; industry?: string; website?: string; timezone: string };
  platform: { engine: string; orchestrator: string; database: string; max_upload_mb: number; agents: number; offline: boolean };
  integrations: { key: string; name: string; status: string; detail: string }[];
}

const PREFS = [['approval_alerts', 'Alert me when candidates are ready for review'], ['agent_failures', 'Alert me when an agent run fails'], ['email_digest', 'Daily recruitment digest']];

function ProfileTab() {
  const { user, refresh } = useAuth();
  const toast = useToast();
  const [f, setF] = useState({ full_name: user?.full_name || '', title: user?.title || '' });
  const [prefs, setPrefs] = useState<Record<string, boolean>>(user?.notification_prefs || {});
  const [pw, setPw] = useState({ current_password: '', new_password: '' });
  const [busy, setBusy] = useState<string | null>(null);
  const save = async (kind: string, body: object) => {
    setBusy(kind);
    try { await api.patch('/users/me', body); toast('success', 'Saved'); await refresh(); if (kind === 'pw') setPw({ current_password: '', new_password: '' }); } catch (e) { toast('error', errMsg(e)); } finally { setBusy(null); }
  };
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card title="Your profile">
        <div className="space-y-4">
          <Field label="Full name"><input className="input" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
          <Field label="Job title"><input className="input" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
          <Field label="Email"><input className="input" value={user?.email} disabled /></Field>
          <div className="flex justify-end"><Button loading={busy === 'p'} onClick={() => save('p', f)}>Save profile</Button></div>
        </div>
      </Card>
      <div className="space-y-6">
        <Card title="Notification settings">
          <div className="space-y-3">
            {PREFS.map(([k, label]) => (
              <label key={k} className="flex cursor-pointer items-center justify-between gap-3 text-sm">
                <span className="text-slate-700">{label}</span>
                <input type="checkbox" className="h-5 w-9 cursor-pointer appearance-none rounded-full bg-slate-200 transition before:block before:h-4 before:w-4 before:translate-x-0.5 before:translate-y-0.5 before:rounded-full before:bg-white before:shadow before:transition checked:bg-brand-500 checked:before:translate-x-4"
                  checked={!!prefs[k]} onChange={(e) => setPrefs({ ...prefs, [k]: e.target.checked })} />
              </label>
            ))}
            <div className="flex justify-end"><Button variant="secondary" loading={busy === 'n'} onClick={() => save('n', { notification_prefs: prefs })}>Save preferences</Button></div>
          </div>
        </Card>
        <Card title={<span className="flex items-center gap-2"><KeyRound className="h-4 w-4 text-slate-400" />Change password</span>}>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Current password"><input className="input" type="password" value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} /></Field>
            <Field label="New password" hint="At least 8 characters"><input className="input" type="password" value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} /></Field>
          </div>
          <div className="mt-4 flex justify-end"><Button variant="secondary" disabled={pw.new_password.length < 8 || !pw.current_password} loading={busy === 'pw'} onClick={() => save('pw', pw)}>Update password</Button></div>
        </Card>
      </div>
    </div>
  );
}

function OrgTab({ s, onSaved }: { s: S; onSaved: () => void }) {
  const { can } = useAuth();
  const toast = useToast();
  const [f, setF] = useState(s.organization);
  const [busy, setBusy] = useState(false);
  useEffect(() => setF(s.organization), [s]);
  const save = async () => { setBusy(true); try { await api.patch('/settings/organization', f); toast('success', 'Organization updated'); onSaved(); } catch (e) { toast('error', errMsg(e)); } finally { setBusy(false); } };
  return (
    <Card title={<span className="flex items-center gap-2"><Building2 className="h-4 w-4 text-slate-400" />Organization details</span>}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Name"><input className="input" disabled={!can('admin')} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
        <Field label="Industry"><input className="input" disabled={!can('admin')} value={f.industry || ''} onChange={(e) => setF({ ...f, industry: e.target.value })} /></Field>
        <Field label="Website"><input className="input" disabled={!can('admin')} value={f.website || ''} onChange={(e) => setF({ ...f, website: e.target.value })} /></Field>
        <Field label="Timezone"><input className="input" disabled={!can('admin')} value={f.timezone} onChange={(e) => setF({ ...f, timezone: e.target.value })} /></Field>
      </div>
      {can('admin') && <div className="mt-4 flex justify-end"><Button loading={busy} onClick={save}>Save</Button></div>}
    </Card>
  );
}

function UsersTab() {
  const toast = useToast();
  const { user: me } = useAuth();
  const { data, loading, error, reload } = useApi<{ items: User[] }>('/users');
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ full_name: '', email: '', password: '', role: 'recruiter', title: '' });
  const [busy, setBusy] = useState(false);
  const create = async () => { setBusy(true); try { await api.post('/users', f); toast('success', 'User created'); setOpen(false); setF({ full_name: '', email: '', password: '', role: 'recruiter', title: '' }); reload(); } catch (e) { toast('error', errMsg(e)); } finally { setBusy(false); } };
  const update = async (u: User, body: object) => { try { await api.patch(`/users/${u.id}`, body); toast('success', 'User updated'); reload(true); } catch (e) { toast('error', errMsg(e)); } };
  if (error) return <ErrorState message={error} onRetry={reload} />;
  return (
    <Card title="User management" action={<Button size="sm" icon={<UserPlus className="h-3.5 w-3.5" />} onClick={() => setOpen(true)}>Add user</Button>}>
      {loading ? <SkeletonRows /> : (
        <div className="-mx-5 overflow-x-auto"><table className="w-full text-sm">
          <thead><tr className="border-b border-slate-100 text-left text-xs uppercase tracking-wide text-slate-400"><th className="px-5 pb-2 font-medium">User</th><th className="pb-2 font-medium">Role</th><th className="pb-2 font-medium">Last login</th><th className="px-5 pb-2 text-right font-medium">Access</th></tr></thead>
          <tbody className="divide-y divide-slate-100">{data?.items.map((u) => (
            <tr key={u.id}><td className="px-5 py-3"><p className="font-medium">{u.full_name}</p><p className="text-xs text-slate-500">{u.email}{u.title && ` · ${u.title}`}</p></td>
              <td className="py-3"><select aria-label={`Role for ${u.full_name}`} className="input !w-32 !py-1.5 text-xs" value={u.role} disabled={u.id === me?.id} onChange={(e) => update(u, { role: e.target.value })}><option value="admin">Admin</option><option value="recruiter">Recruiter</option><option value="viewer">Viewer</option></select></td>
              <td className="py-3 text-xs text-slate-500">{u.last_login_at ? timeAgo(u.last_login_at) : 'Never'}</td>
              <td className="px-5 py-3 text-right">{u.id === me?.id ? <Badge tone="indigo">You</Badge> : <Button size="sm" variant={u.is_active ? 'danger' : 'secondary'} onClick={() => update(u, { is_active: !u.is_active })}>{u.is_active ? 'Disable' : 'Enable'}</Button>}</td></tr>))}</tbody>
        </table></div>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title="Add user" footer={<><Button variant="secondary" onClick={() => setOpen(false)}>Cancel</Button><Button loading={busy} onClick={create}>Create user</Button></>}>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Full name"><input className="input" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
          <Field label="Email"><input className="input" type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
          <Field label="Temporary password" hint="Min 8 characters"><input className="input" type="password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
          <Field label="Role"><select className="input" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}><option value="recruiter">Recruiter</option><option value="viewer">Viewer (read-only)</option><option value="admin">Admin</option></select></Field>
          <div className="sm:col-span-2"><Field label="Title"><input className="input" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field></div>
        </div>
      </Modal>
    </Card>
  );
}

function PlatformTab({ s }: { s: S }) {
  const { can } = useAuth();
  const toast = useToast();
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const logs = useApi<{ items: { id: number; action: string; entity_type?: string; entity_id?: number; user?: string; created_at: string }[] }>(can('admin') ? '/settings/audit-logs' : null);
  const reset = async () => {
    setBusy(true);
    try { const r = await api.post('/settings/reset-sample-data', {}, { timeout: 300000 }); toast('success', `Workspace reset — ${r.data.candidates} candidates reloaded`); setConfirm(false); setTimeout(() => window.location.assign('/'), 800); }
    catch (e) { toast('error', errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card title={<span className="flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-slate-400" />Platform & integrations</span>}>
        <dl className="mb-5 grid grid-cols-2 gap-3 text-sm">
          <div><dt className="label">AI engine</dt><dd>{s.platform.engine}</dd></div>
          <div><dt className="label">Orchestration</dt><dd>{s.platform.orchestrator} · {s.platform.agents} agents</dd></div>
          <div><dt className="label">Database</dt><dd className="capitalize">{s.platform.database}</dd></div>
          <div><dt className="label">Upload limit</dt><dd>{s.platform.max_upload_mb} MB per file</dd></div>
        </dl>
        <ul className="space-y-2.5">{s.integrations.map((i) => (
          <li key={i.key} className="flex items-start gap-3 rounded-xl border border-slate-100 p-3">
            {i.status === 'active' ? <CheckCircle2 className="mt-0.5 h-4 w-4 text-emerald-500" /> : <Circle className="mt-0.5 h-4 w-4 text-slate-300" />}
            <div className="flex-1"><p className="text-sm font-medium">{i.name}</p><p className="text-xs text-slate-500">{i.detail}</p></div>
            <Badge tone={i.status === 'active' ? 'green' : 'slate'}>{i.status === 'active' ? 'Active' : 'Not connected'}</Badge>
          </li>))}</ul>
        <p className="mt-4 text-xs text-slate-400">All candidate data is processed and stored on this machine. API keys are never required or sent to the browser.</p>
      </Card>
      <div className="space-y-6">
        {can('admin') && (
          <Card title={<span className="flex items-center gap-2"><Database className="h-4 w-4 text-slate-400" />Sample workspace</span>}>
            <p className="text-sm text-slate-600">Rebuild the workspace with the bundled sample jobs and fictional candidate resumes. All agents re-run the full workflow over every resume. This deletes all current data.</p>
            <Button variant="danger" className="mt-4" icon={<RotateCcw className="h-4 w-4" />} onClick={() => setConfirm(true)}>Reset to sample data</Button>
          </Card>
        )}
        {can('admin') && (
          <Card title="Audit log">
            {logs.loading ? <SkeletonRows rows={4} /> : (
              <ul className="scroll-thin max-h-80 space-y-2 overflow-y-auto text-sm">{logs.data?.items.map((l) => (
                <li key={l.id} className="flex justify-between gap-3 border-b border-slate-50 pb-2"><span><code className="text-xs font-semibold text-brand-700">{l.action}</code>{l.entity_type && <span className="text-xs text-slate-400"> · {l.entity_type} #{l.entity_id}</span>}<br /><span className="text-xs text-slate-500">{l.user || 'system'}</span></span><span className="shrink-0 text-xs text-slate-400">{fmtDate(l.created_at, true)}</span></li>))}</ul>
            )}
          </Card>
        )}
      </div>
      <Modal open={confirm} onClose={() => setConfirm(false)} title="Reset workspace?"
        footer={<><Button variant="secondary" onClick={() => setConfirm(false)}>Cancel</Button><Button variant="danger" loading={busy} onClick={reset}>Delete data & reset</Button></>}>
        <p className="text-sm text-slate-600">All jobs, candidates, resumes, assessments, interviews and emails will be replaced with the sample workspace. This usually takes 10–20 seconds.</p>
      </Modal>
    </div>
  );
}

export default function SettingsPage() {
  const { can } = useAuth();
  const { data, loading, error, reload } = useApi<S>('/settings');
  const [tab, setTab] = useState<'profile' | 'org' | 'users' | 'platform'>('profile');
  const tabs = [{ key: 'profile' as const, label: 'Profile' }, { key: 'org' as const, label: 'Organization' }, ...(can('admin') ? [{ key: 'users' as const, label: 'Users' }] : []), { key: 'platform' as const, label: 'Platform & integrations' }];
  return (
    <>
      <PageHeader title="Settings" subtitle="Account, organization, users and platform configuration" />
      <div className="mb-6"><Tabs value={tab} onChange={setTab} tabs={tabs} /></div>
      {error ? <ErrorState message={error} onRetry={reload} /> : loading || !data ? <SkeletonRows rows={6} /> : (
        <>{tab === 'profile' && <ProfileTab />}{tab === 'org' && <OrgTab s={data} onSaved={reload} />}{tab === 'users' && <UsersTab />}{tab === 'platform' && <PlatformTab s={data} />}</>
      )}
    </>
  );
}
