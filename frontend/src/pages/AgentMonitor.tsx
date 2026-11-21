import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Bot, CalendarClock, CheckCircle2, Clock, FileSearch, GitBranch, Inbox, Loader2, Mail, Radio, Scale, ScanSearch, Wrench, XCircle } from 'lucide-react';
import { api, errMsg, TOKEN_KEY, useApi } from '../lib/api';
import { fmtDate, timeAgo } from '../lib/format';
import type { AgentEvent, Execution, Paged } from '../lib/types';
import { Badge, Card, cx, EmptyState, ErrorState, Modal, PageHeader, Pagination, SkeletonRows } from '../components/ui';

interface AgentInfo { name: string; description: string; runs: number; success: number; failed: number; running: number; avg_duration_ms: number | null; last_run: Execution | null }

const ICONS: Record<string, any> = {
  'Resume Intake Agent': Inbox, 'Resume Intelligence Agent': ScanSearch, 'Job Analysis Agent': FileSearch, 'Candidate Matching Agent': Scale,
  'Recruitment Decision Support Agent': Bot, 'Interview Scheduling Agent': CalendarClock, 'Communication Agent': Mail,
};
const FLOW = [
  ['Resume Intake', 'intake'], ['Resume Intelligence', 'intelligence'], ['Job Analysis', 'job_analysis'], ['Candidate Matching', 'matching'],
  ['Decision Support', 'decision'], ['Recruiter approval', 'human'], ['Interview Scheduling', 'scheduling'], ['Recruiter confirms', 'human'], ['Communication', 'communication'],
];

function StatusIcon({ s }: { s: string }) {
  if (s === 'success') return <CheckCircle2 className="h-4 w-4 text-emerald-500" />;
  if (s === 'failed') return <XCircle className="h-4 w-4 text-rose-500" />;
  if (s === 'running') return <Loader2 className="h-4 w-4 animate-spin text-brand-500" />;
  return <Clock className="h-4 w-4 text-slate-400" />;
}

function useLiveEvents() {
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const [mode, setMode] = useState<'live' | 'polling'>('polling');
  const last = useRef(0);
  useEffect(() => {
    let ws: WebSocket | null = null;
    let poll: ReturnType<typeof setInterval> | null = null;
    let closed = false;
    const push = (items: AgentEvent[]) => {
      if (!items.length) return;
      last.current = Math.max(last.current, ...items.map((i) => i.id));
      setEvents((x) => [...items.reverse(), ...x].filter((e, i, arr) => arr.findIndex((z) => z.id === e.id) === i).slice(0, 60));
    };
    const startPolling = () => {
      if (poll || closed) return;
      setMode('polling');
      poll = setInterval(() => api.get(`/agents/events?after_id=${last.current}`).then((r) => push(r.data.items)).catch(() => {}), 3000);
    };
    api.get('/agents/events?limit=30').then((r) => push(r.data.items)).catch(() => {});
    try {
      const proto = location.protocol === 'https:' ? 'wss' : 'ws';
      ws = new WebSocket(`${proto}://${location.host}/api/agents/ws?token=${localStorage.getItem(TOKEN_KEY) || ''}`);
      ws.onopen = () => setMode('live');
      ws.onmessage = (m) => { try { const d = JSON.parse(m.data); if (d.type === 'events') push(d.items); } catch { /* ignore */ } };
      ws.onerror = () => startPolling();
      ws.onclose = () => startPolling();
    } catch { startPolling(); }
    return () => { closed = true; ws?.close(); if (poll) clearInterval(poll); };
  }, []);
  return { events, mode };
}

function WorkflowModal({ id, onClose }: { id: string | null; onClose: () => void }) {
  const { data, loading, error } = useApi<{ executions: Execution[]; events: AgentEvent[] }>(id ? `/agents/workflows/${id}` : null, [id]);
  return (
    <Modal open={!!id} onClose={onClose} title={`Workflow ${id}`} wide>
      {error ? <ErrorState message={error} /> : loading || !data ? <SkeletonRows rows={5} /> : (
        <ol className="relative space-y-5 border-l border-slate-200 pl-6">
          {data.executions.map((e) => (
            <li key={e.id} className="relative">
              <span className="absolute -left-[33px] top-0 rounded-full bg-white p-0.5"><StatusIcon s={e.status} /></span>
              <div className="flex flex-wrap items-center gap-2"><p className="font-medium">{e.agent_name}</p><Badge tone={e.status === 'success' ? 'green' : e.status === 'failed' ? 'rose' : 'slate'}>{e.status}</Badge>
                <span className="text-xs text-slate-400">{e.duration_ms ?? '—'} ms{e.attempts > 1 && ` · ${e.attempts} attempts`}</span></div>
              <p className="text-sm text-slate-600">{e.summary}</p>
              {e.error && <p className="mt-1 rounded-lg bg-rose-50 px-2 py-1 font-mono text-xs text-rose-700">{e.error}</p>}
              {e.tool_invocations.length > 0 && (
                <ul className="mt-2 space-y-1">{e.tool_invocations.map((t, i) => (
                  <li key={i} className="flex items-start gap-2 rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs"><Wrench className="mt-0.5 h-3 w-3 shrink-0 text-slate-400" /><span><code className="font-semibold text-brand-700">{t.tool}</code> — {t.summary}</span></li>))}</ul>
              )}
            </li>
          ))}
        </ol>
      )}
    </Modal>
  );
}

export default function AgentMonitor() {
  const [params, setParams] = useSearchParams();
  const agents = useApi<{ items: AgentInfo[] }>('/agents');
  const [agent, setAgent] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const q = new URLSearchParams({ page: String(page), page_size: '15' });
  if (agent) q.set('agent', agent);
  if (status) q.set('status', status);
  const execs = useApi<Paged<Execution>>(`/agents/executions?${q}`, [q.toString()]);
  const { events, mode } = useLiveEvents();
  const workflow = params.get('workflow');
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    const t = setInterval(() => { agents.reload(true); execs.reload(true); }, 8000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q.toString()]);

  const graph = useApi<{ nodes: string[]; edges: { source: string; target: string; conditional: boolean }[] }>('/agents/graph');
  useEffect(() => { if (graph.error) setErr(errMsg(graph.error)); }, [graph.error]);

  return (
    <>
      <PageHeader title="AI Agent Monitor" subtitle="Real execution records from the LangGraph workflow — status, tools invoked, duration and errors."
        actions={<Badge tone={mode === 'live' ? 'green' : 'sky'}><Radio className="h-3 w-3" />{mode === 'live' ? 'Live stream' : 'Auto-refresh'}</Badge>} />
      {agents.error ? <ErrorState message={agents.error} onRetry={agents.reload} /> : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {(agents.data?.items || Array.from({ length: 7 }).map(() => null)).map((a, i) => {
            if (!a) return <div key={i} className="skeleton h-40" />;
            const Icon = ICONS[a.name] || Bot;
            return (
              <button key={a.name} onClick={() => { setAgent(agent === a.name ? '' : a.name); setPage(1); }} className={cx('card hover-lift p-4 text-left', agent === a.name && 'ring-2 ring-brand-400')}>
                <div className="flex items-start gap-3">
                  <div className="rounded-xl bg-gradient-to-br from-brand-500 to-violet-500 p-2 text-white"><Icon className="h-4 w-4" /></div>
                  <div className="min-w-0"><p className="text-sm font-semibold leading-tight">{a.name}</p><p className="mt-1 line-clamp-2 text-xs text-slate-500">{a.description}</p></div>
                </div>
                <div className="mt-3 grid grid-cols-3 gap-1 text-center text-xs">
                  <div><p className="text-base font-semibold">{a.runs}</p><p className="text-slate-400">runs</p></div>
                  <div><p className="text-base font-semibold text-emerald-600">{a.success}</p><p className="text-slate-400">ok</p></div>
                  <div><p className={cx('text-base font-semibold', a.failed ? 'text-rose-600' : 'text-slate-300')}>{a.failed}</p><p className="text-slate-400">failed</p></div>
                </div>
                <p className="mt-2 truncate text-[11px] text-slate-400">{a.last_run ? `Last: ${a.last_run.current_task} · ${timeAgo(a.last_run.started_at)}` : 'Not run yet'}{a.avg_duration_ms != null && ` · avg ${a.avg_duration_ms} ms`}</p>
              </button>
            );
          })}
          <div className="card flex flex-col justify-center p-4 text-sm">
            <p className="flex items-center gap-2 font-semibold"><GitBranch className="h-4 w-4 text-brand-500" />LangGraph orchestration</p>
            <p className="mt-1 text-xs text-slate-500">{graph.data ? `7 agents · ${graph.data.nodes.length - 2} graph nodes · ${graph.data.edges.filter((e) => e.conditional).length} conditional edges` : 'Loading graph…'}</p>
            {err && <p className="text-xs text-rose-600">{err}</p>}
          </div>
        </div>
      )}

      <Card title="Workflow" className="mt-6">
        <div className="scroll-thin flex items-center gap-2 overflow-x-auto pb-1">
          {FLOW.map(([label, kind], i) => (
            <div key={i} className="flex items-center gap-2">
              <div className={cx('whitespace-nowrap rounded-xl px-3 py-2 text-xs font-semibold', kind === 'human' ? 'border border-dashed border-amber-300 bg-amber-50 text-amber-700' : 'bg-brand-50 text-brand-700')}>{label}</div>
              {i < FLOW.length - 1 && <span className="text-slate-300">→</span>}
            </div>
          ))}
        </div>
      </Card>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <div className="card overflow-hidden lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-3.5">
            <h3 className="text-sm font-semibold">Executions{agent && ` · ${agent}`}</h3>
            <select aria-label="Status filter" className="input !w-36 !py-1.5 text-xs" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
              <option value="">All statuses</option><option value="success">Success</option><option value="failed">Failed</option><option value="skipped">Skipped</option><option value="running">Running</option>
            </select>
          </div>
          {execs.error ? <div className="p-5"><ErrorState message={execs.error} onRetry={execs.reload} /></div> : execs.loading ? <div className="p-5"><SkeletonRows rows={8} /></div> : !execs.data?.items.length ? <EmptyState title="No executions" /> : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-slate-50/80 text-left text-xs uppercase tracking-wide text-slate-500"><tr>
                    <th className="px-5 py-2.5 font-medium">Agent / task</th><th className="px-3 py-2.5 font-medium">Summary</th><th className="px-3 py-2.5 font-medium">Tools</th><th className="px-3 py-2.5 font-medium">Duration</th><th className="px-5 py-2.5 font-medium">When</th></tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {execs.data.items.map((e) => (
                      <tr key={e.id} className="cursor-pointer hover:bg-slate-50" onClick={() => setParams({ workflow: e.workflow_id })}>
                        <td className="px-5 py-3"><div className="flex items-center gap-2"><StatusIcon s={e.status} /><div><p className="font-medium">{e.agent_name}</p><p className="font-mono text-[11px] text-slate-400">{e.workflow_id}</p></div></div></td>
                        <td className="max-w-xs px-3 py-3"><p className="line-clamp-2 text-slate-600">{e.error ? <span className="text-rose-600">{e.error}</span> : e.summary}</p></td>
                        <td className="px-3 py-3 text-slate-500">{e.tool_invocations.length}</td>
                        <td className="px-3 py-3 text-slate-500">{e.duration_ms ?? '—'} ms</td>
                        <td className="whitespace-nowrap px-5 py-3 text-xs text-slate-400">{fmtDate(e.started_at, true)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={execs.data.page} pageSize={execs.data.page_size} total={execs.data.total} onChange={setPage} />
            </>
          )}
        </div>
        <Card title="Live event feed">
          {events.length === 0 ? <p className="text-sm text-slate-400">Waiting for agent activity…</p> : (
            <ul className="scroll-thin max-h-[640px] space-y-2.5 overflow-y-auto">
              {events.map((e) => (
                <li key={e.id} className="fade-in flex gap-2.5 text-sm">
                  <span className={cx('mt-1.5 h-2 w-2 shrink-0 rounded-full', e.event_type === 'failed' ? 'bg-rose-500' : e.event_type === 'completed' ? 'bg-emerald-500' : e.event_type === 'tool_call' ? 'bg-sky-400' : e.event_type === 'retry' ? 'bg-amber-500' : 'bg-brand-400')} />
                  <div className="min-w-0"><p className="text-slate-700">{e.message}</p><p className="text-[11px] text-slate-400">{e.agent_name} · {e.event_type} · {timeAgo(e.created_at)}</p></div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
      <WorkflowModal id={workflow} onClose={() => setParams({})} />
    </>
  );
}
