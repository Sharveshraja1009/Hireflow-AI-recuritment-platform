import { DragEvent, useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { CheckCircle2, CloudUpload, Copy, FileText, Loader2, RotateCcw, Trash2, XCircle } from 'lucide-react';
import { api, errMsg, useApi } from '../lib/api';
import { useAuth } from '../lib/auth';
import { fileSize, timeAgo } from '../lib/format';
import type { Job, Paged, Resume } from '../lib/types';
import { Badge, Button, Card, cx, EmptyState, PageHeader, SkeletonRows, useToast } from '../components/ui';

const MAX_MB = 10;
const OK_EXT = ['pdf', 'docx'];

interface Item {
  key: string;
  file: File;
  status: 'ready' | 'invalid' | 'uploading' | 'queued' | 'validated' | 'extracting' | 'extracted' | 'failed' | 'duplicate' | 'rejected' | 'uploaded';
  progress: number;
  error?: string;
  resumeId?: number;
  candidateId?: number | null;
}

export function validateFile(f: File): string | null {
  const ext = f.name.split('.').pop()?.toLowerCase() || '';
  if (!OK_EXT.includes(ext)) return 'Only PDF and DOCX files are supported';
  if (f.size > MAX_MB * 1024 * 1024) return `File exceeds ${MAX_MB} MB`;
  if (f.size === 0) return 'File is empty';
  return null;
}

const STATUS_VIEW: Record<string, { label: string; tone: any }> = {
  ready: { label: 'Ready', tone: 'slate' }, invalid: { label: 'Invalid', tone: 'rose' }, uploading: { label: 'Uploading', tone: 'sky' },
  queued: { label: 'Queued', tone: 'sky' }, uploaded: { label: 'Queued', tone: 'sky' }, validated: { label: 'Validated', tone: 'sky' },
  extracting: { label: 'Extracting', tone: 'violet' }, extracted: { label: 'Profile extracted', tone: 'green' },
  failed: { label: 'Extraction failed', tone: 'rose' }, duplicate: { label: 'Duplicate', tone: 'amber' }, rejected: { label: 'Rejected', tone: 'rose' },
};

export default function UploadPage() {
  const { can } = useAuth();
  const toast = useToast();
  const [params] = useSearchParams();
  const [jobId, setJobId] = useState(params.get('job') || '');
  const [items, setItems] = useState<Item[]>([]);
  const [drag, setDrag] = useState(false);
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const jobs = useApi<Paged<Job>>('/jobs?status=open&page_size=100');
  const recent = useApi<Paged<Resume>>('/resumes?page_size=10');

  const add = (files: FileList | File[]) => {
    const next = Array.from(files).map((f) => {
      const err = validateFile(f);
      return { key: `${f.name}-${f.size}-${Math.random()}`, file: f, status: err ? 'invalid' : 'ready', progress: 0, error: err || undefined } as Item;
    });
    setItems((x) => [...x, ...next]);
  };

  const onDrop = (e: DragEvent) => { e.preventDefault(); setDrag(false); if (e.dataTransfer.files.length) add(e.dataTransfer.files); };
  const patch = (key: string, p: Partial<Item>) => setItems((x) => x.map((i) => (i.key === key ? { ...i, ...p } : i)));

  // poll extraction status of queued resumes
  const pending = items.filter((i) => i.resumeId && ['queued', 'uploaded', 'validated', 'extracting'].includes(i.status));
  useEffect(() => {
    if (!pending.length) return;
    const t = setInterval(async () => {
      try {
        const r = await api.get<{ items: Resume[] }>(`/resumes/status?ids=${pending.map((p) => p.resumeId).join(',')}`);
        setItems((x) => x.map((i) => {
          const m = r.data.items.find((z) => z.id === i.resumeId);
          return m ? { ...i, status: m.status as Item['status'], error: m.error || undefined, candidateId: m.candidate_id } : i;
        }));
        if (r.data.items.every((z) => ['extracted', 'failed', 'duplicate'].includes(z.status))) recent.reload(true);
      } catch { /* keep polling */ }
    }, 1200);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pending.map((p) => p.resumeId).join(',')]);

  const upload = async () => {
    const ready = items.filter((i) => i.status === 'ready');
    if (!ready.length) return;
    setBusy(true);
    for (const it of ready) {
      patch(it.key, { status: 'uploading', progress: 0 });
      const fd = new FormData();
      fd.append('files', it.file);
      if (jobId) fd.append('job_id', jobId);
      try {
        const r = await api.post('/resumes/upload', fd, { onUploadProgress: (e) => patch(it.key, { progress: e.total ? Math.round((e.loaded / e.total) * 100) : 50 }) });
        const res = r.data.results[0];
        patch(it.key, { status: res.status, progress: 100, error: res.error, resumeId: res.resume_id, candidateId: res.candidate_id });
      } catch (e) {
        patch(it.key, { status: 'rejected', error: errMsg(e) });
      }
    }
    setBusy(false);
    toast('info', 'Files handed to the Resume Intake Agent');
  };

  const reprocess = async (r: Resume) => {
    try { await api.post(`/resumes/${r.id}/reprocess`); toast('success', 'Re-processing started'); setTimeout(() => recent.reload(true), 1500); } catch (e) { toast('error', errMsg(e)); }
  };

  const readyCount = items.filter((i) => i.status === 'ready').length;
  return (
    <>
      <PageHeader title="Resume upload" subtitle="Drop PDF or DOCX resumes. Agents validate, de-duplicate, extract and — if a job is selected — match each candidate." />
      {!can('recruiter') ? <div className="card"><EmptyState title="Recruiter access required" message="Your role can view candidates but not upload resumes." /></div> : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            <div className="card p-5">
              <label className="label" htmlFor="job">Apply uploads to job (optional)</label>
              <select id="job" className="input" value={jobId} onChange={(e) => setJobId(e.target.value)}>
                <option value="">Talent pool only — extract profiles without matching</option>
                {jobs.data?.items.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}
              </select>
            </div>
            <div role="button" tabIndex={0} aria-label="Drop resumes here or click to browse"
              onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={onDrop}
              onClick={() => input.current?.click()} onKeyDown={(e) => e.key === 'Enter' && input.current?.click()}
              className={cx('flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-14 text-center transition',
                drag ? 'border-brand-500 bg-brand-50' : 'border-slate-300 bg-white hover:border-brand-400 hover:bg-brand-50/30')}>
              <div className="mb-4 rounded-2xl bg-gradient-to-br from-brand-500 to-violet-500 p-4 text-white shadow-lg shadow-brand-500/30"><CloudUpload className="h-8 w-8" /></div>
              <p className="font-semibold text-slate-800">Drag & drop resumes here</p>
              <p className="mt-1 text-sm text-slate-500">or click to browse · PDF, DOCX · up to {MAX_MB} MB each · multiple files</p>
              <input ref={input} type="file" multiple accept=".pdf,.docx" className="hidden" data-testid="file-input" onChange={(e) => { if (e.target.files) add(e.target.files); e.target.value = ''; }} />
            </div>
            {items.length > 0 && (
              <Card title={`Files (${items.length})`} action={<div className="flex gap-2">
                <Button variant="ghost" size="sm" icon={<Trash2 className="h-3.5 w-3.5" />} onClick={() => setItems([])} disabled={busy}>Clear</Button>
                <Button size="sm" loading={busy} disabled={!readyCount} onClick={upload}>Upload {readyCount || ''} file{readyCount === 1 ? '' : 's'}</Button></div>}>
                <ul className="divide-y divide-slate-100">
                  {items.map((i) => {
                    const v = STATUS_VIEW[i.status];
                    const spin = ['uploading', 'queued', 'uploaded', 'validated', 'extracting'].includes(i.status);
                    return (
                      <li key={i.key} className="py-3">
                        <div className="flex items-center gap-3">
                          <FileText className="h-5 w-5 shrink-0 text-slate-400" />
                          <div className="min-w-0 flex-1"><p className="truncate text-sm font-medium">{i.file.name}</p><p className="text-xs text-slate-400">{fileSize(i.file.size)}{i.error && <span className="ml-2 text-rose-600">{i.error}</span>}</p></div>
                          {spin ? <Loader2 className="h-4 w-4 animate-spin text-brand-500" /> : i.status === 'extracted' ? <CheckCircle2 className="h-4 w-4 text-emerald-500" /> : i.status === 'duplicate' ? <Copy className="h-4 w-4 text-amber-500" /> : ['failed', 'invalid', 'rejected'].includes(i.status) ? <XCircle className="h-4 w-4 text-rose-500" /> : null}
                          <Badge tone={v.tone}>{v.label}</Badge>
                          {i.candidateId && ['extracted', 'duplicate'].includes(i.status) && <Link className="text-xs font-medium text-brand-600 hover:underline" to={`/candidates/${i.candidateId}`}>View profile</Link>}
                          {i.status === 'ready' && <button aria-label="Remove" className="text-slate-300 hover:text-slate-600" onClick={() => setItems((x) => x.filter((z) => z.key !== i.key))}><XCircle className="h-4 w-4" /></button>}
                        </div>
                        {i.status === 'uploading' && <div className="ml-8 mt-2 h-1.5 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-brand-500 transition-all" style={{ width: `${i.progress}%` }} /></div>}
                      </li>
                    );
                  })}
                </ul>
              </Card>
            )}
          </div>
          <Card title="Recent uploads">
            {recent.loading ? <SkeletonRows rows={5} /> : !recent.data?.items.length ? <p className="text-sm text-slate-400">No uploads yet</p> : (
              <ul className="space-y-3">
                {recent.data.items.map((r) => (
                  <li key={r.id} className="rounded-xl border border-slate-100 p-3">
                    <div className="flex items-center justify-between gap-2"><p className="truncate text-sm font-medium">{r.candidate_name || r.original_filename}</p><Badge tone={STATUS_VIEW[r.status]?.tone || 'slate'}>{STATUS_VIEW[r.status]?.label || r.status}</Badge></div>
                    <p className="truncate text-xs text-slate-400">{r.original_filename} · {timeAgo(r.created_at)}</p>
                    {r.error && <p className="mt-1 text-xs text-rose-600">{r.error}</p>}
                    <div className="mt-1.5 flex gap-3">
                      {r.candidate_id && <Link to={`/candidates/${r.candidate_id}`} className="text-xs font-medium text-brand-600 hover:underline">Profile</Link>}
                      {r.workflow_id && <Link to={`/agents?workflow=${r.workflow_id}`} className="text-xs font-medium text-slate-500 hover:underline">Agent timeline</Link>}
                      {r.status === 'failed' && <button className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:underline" onClick={() => reprocess(r)}><RotateCcw className="h-3 w-3" />Retry</button>}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      )}
    </>
  );
}
