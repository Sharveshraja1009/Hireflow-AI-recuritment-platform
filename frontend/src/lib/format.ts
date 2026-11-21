export const STATUS_LABELS: Record<string, string> = {
  applied: 'Applied',
  processing: 'Processing',
  awaiting_review: 'Awaiting Review',
  shortlisted: 'Shortlisted',
  interview_scheduled: 'Interview Scheduled',
  interview_completed: 'Interview Completed',
  offer_stage: 'Offer Stage',
  hired: 'Hired',
  withdrawn: 'Withdrawn',
};
export const PIPELINE_STATUSES = Object.keys(STATUS_LABELS);

export const STATUS_TONE: Record<string, Tone> = {
  applied: 'slate',
  processing: 'sky',
  awaiting_review: 'amber',
  shortlisted: 'indigo',
  interview_scheduled: 'violet',
  interview_completed: 'cyan',
  offer_stage: 'emerald',
  hired: 'green',
  withdrawn: 'slate',
};

export type Tone = 'slate' | 'sky' | 'amber' | 'indigo' | 'violet' | 'cyan' | 'emerald' | 'green' | 'rose' | 'orange';

export const REC_TONE: Record<string, Tone> = {
  strong_match: 'green',
  potential_match: 'indigo',
  needs_review: 'amber',
  low_alignment: 'orange',
};
export const REC_SHORT: Record<string, string> = {
  strong_match: 'Strong match',
  potential_match: 'Potential fit',
  needs_review: 'Needs review',
  low_alignment: 'Low alignment',
};

export const COMM_LABELS: Record<string, string> = {
  acknowledgement: 'Application acknowledgement',
  interview_invitation: 'Interview invitation',
  follow_up: 'Follow-up',
  interview_reminder: 'Interview reminder',
};

/** Server timestamps are naive UTC; mark them as UTC so the browser shows local time. */
export function utc(s: string) {
  return /[zZ]|[+-]\d\d:\d\d$/.test(s) ? s : s + 'Z';
}

export function fmtDate(s?: string | null, withTime = false) {
  if (!s) return '—';
  const d = new Date(utc(s));
  return d.toLocaleString(undefined, withTime
    ? { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }
    : { day: 'numeric', month: 'short', year: 'numeric' });
}

export function fmtTime(s?: string | null) {
  if (!s) return '—';
  return new Date(s).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });
}

export function fmtSlot(s: { start: string; end: string }) {
  const a = new Date(s.start);
  return `${a.toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' })} · ${fmtTime(s.start)} – ${fmtTime(s.end)}`;
}

export function timeAgo(s?: string | null) {
  if (!s) return '';
  const diff = (Date.now() - new Date(utc(s)).getTime()) / 1000;
  if (diff < 60) return 'just now';
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

export function pct(n?: number | null) {
  return n == null ? '—' : `${Math.round(n * 100)}%`;
}

export function initials(name?: string | null) {
  return (name || '?').split(/\s+/).map((p) => p[0]).slice(0, 2).join('').toUpperCase();
}

export function fileSize(b: number) {
  return b < 1024 * 1024 ? `${(b / 1024).toFixed(0)} KB` : `${(b / 1024 / 1024).toFixed(1)} MB`;
}

export function scoreColor(score?: number | null) {
  if (score == null) return '#94a3b8';
  if (score >= 75) return '#16a34a';
  if (score >= 55) return '#4f46e5';
  if (score >= 40) return '#d97706';
  return '#ea580c';
}
