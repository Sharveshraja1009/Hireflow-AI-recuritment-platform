import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';
import { AssessmentPanel } from '../components/Assessment';
import { ToastProvider } from '../components/ui';
import { api, TOKEN_KEY } from '../lib/api';
import { AuthProvider } from '../lib/auth';
import type { Assessment } from '../lib/types';
import CandidateDetail from '../pages/CandidateDetail';
import { validateFile } from '../pages/Upload';

const USER = { id: 1, email: 'admin@hireflow.ai', full_name: 'Asha Raman', role: 'admin', is_active: true, notification_prefs: {} };

const ASSESSMENT: Assessment = {
  id: 7, application_id: 3, overall_score: 82.5, required_coverage: 0.8, preferred_coverage: 0.5, experience_alignment: 1, education_alignment: 1,
  matched_required: ['React', 'TypeScript'], matched_preferred: ['Docker'], missing_required: ['PostgreSQL'], missing_preferred: ['AWS'],
  evidence: [{ skill: 'React', type: 'required', excerpt: 'Built a React dashboard' }],
  explanation: 'Covers 4 of 5 required skills (80%).', uncertainties: ['Employment dates could not be determined.'],
  recommendation: 'strong_match', recommendation_label: 'Recommended for shortlist',
  scoring_weights: { required_skills: 0.5, preferred_skills: 0.15, experience: 0.25, education: 0.1 }, created_at: '2026-11-01T10:00:00',
};

const DASH = {
  stats: { total_candidates: 16, total_applications: 18, active_jobs: 4, shortlisted: 7, pending_reviews: 9, interviews_scheduled: 3, applications_this_week: 2, hired: 1 },
  funnel: [{ stage: 'Applied', count: 18 }], status_breakdown: [{ status: 'applied', count: 0 }],
  agent_summary: [{ agent: 'Resume Intake Agent', runs: 16, success: 16, failed: 0 }], recent_activity: [], top_pending: [], upcoming_interviews: [],
};

type Routes = Record<string, unknown>;
function mockGet(routes: Routes) {
  return vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    const key = Object.keys(routes).find((k) => url.startsWith(k));
    if (!key) return { data: { items: [], total: 0, page: 1, page_size: 25, unread: 0 } } as any;
    const v = routes[key];
    if (v instanceof Error) throw v;
    return { data: v } as any;
  });
}

function renderApp(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider><ToastProvider><App /></ToastProvider></AuthProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => localStorage.clear());
afterEach(() => vi.restoreAllMocks());

describe('authentication', () => {
  it('redirects unauthenticated users to the login page', async () => {
    renderApp('/');
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument();
  });

  it('shows the server error message on failed login', async () => {
    vi.spyOn(api, 'post').mockRejectedValue({ response: { status: 401, data: { detail: 'Invalid email or password' } } });
    renderApp('/login');
    fireEvent.change(screen.getByPlaceholderText('you@company.com'), { target: { value: 'a@b.com' } });
    fireEvent.change(screen.getByPlaceholderText('••••••••'), { target: { value: 'wrong' } });
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password');
  });

  it('never presents the product with demo or simulated wording', async () => {
    renderApp('/login');
    await screen.findByRole('heading', { name: 'Welcome back' });
    expect(document.body.textContent).not.toMatch(/demo|simulated|mock/i);
  });
});

describe('dashboard & navigation', () => {
  beforeEach(() => {
    localStorage.setItem(TOKEN_KEY, 't');
    mockGet({ '/auth/me': USER, '/dashboard': DASH, '/notifications': { unread: 0, items: [] } });
  });

  it('renders dashboard statistics from the API', async () => {
    renderApp('/');
    expect(await screen.findByText('Recruitment overview')).toBeInTheDocument();
    const card = (await screen.findByText('Total candidates')).closest('div')!;
    expect(within(card.parentElement as HTMLElement).getByText('16')).toBeInTheDocument();
    expect(screen.getByText('Pending reviews')).toBeInTheDocument();
  });

  it('shows all eleven navigation entries', async () => {
    renderApp('/');
    const nav = await screen.findByRole('navigation', { name: 'Main' });
    for (const label of ['Dashboard', 'Jobs', 'Candidates', 'Resume Upload', 'AI Matching', 'Recruitment Pipeline', 'Interviews', 'Communications', 'AI Agent Monitor', 'Analytics', 'Settings']) {
      expect(within(nav).getByText(label)).toBeInTheDocument();
    }
  });

  it('shows an error state with retry when the API fails', async () => {
    vi.restoreAllMocks();
    mockGet({ '/auth/me': USER, '/candidates': Object.assign(new Error('x'), { response: { data: { detail: 'Database unavailable' } } }), '/notifications': { unread: 0, items: [] } });
    renderApp('/candidates');
    expect(await screen.findByText('Database unavailable')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument();
  });
});

describe('job form', () => {
  it('submits comma-separated skills as arrays', async () => {
    localStorage.setItem(TOKEN_KEY, 't');
    mockGet({
      '/auth/me': USER, '/notifications': { unread: 0, items: [] },
      '/jobs/9': { id: 9, title: 'QA Engineer', description: 'x', required_skills: [], preferred_skills: [], status: 'open', applicants: [], requirement: null, employment_type: 'Full-time', min_experience_years: 0, created_at: '' },
      '/jobs': { items: [], total: 0, page: 1, page_size: 50 },
    });
    const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { id: 9 } } as any);
    renderApp('/jobs');
    fireEvent.click(await screen.findByRole('button', { name: 'New job' }));
    const dialog = screen.getByRole('dialog');
    fireEvent.change(within(dialog).getByPlaceholderText('e.g. Senior Backend Engineer'), { target: { value: 'QA Engineer' } });
    fireEvent.change(within(dialog).getByPlaceholderText('React, TypeScript, PostgreSQL'), { target: { value: 'Testing, Python , ' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Create job' }));
    await waitFor(() => expect(post).toHaveBeenCalled());
    const [url, body] = post.mock.calls[0] as [string, any];
    expect(url).toBe('/jobs');
    expect(body.title).toBe('QA Engineer');
    expect(body.required_skills).toEqual(['Testing', 'Python']);
  });
});

describe('upload validation', () => {
  it('accepts PDF/DOCX and rejects other or oversized files', () => {
    expect(validateFile(new File(['x'], 'cv.pdf'))).toBeNull();
    expect(validateFile(new File(['x'], 'cv.docx'))).toBeNull();
    expect(validateFile(new File(['x'], 'cv.txt'))).toMatch(/Only PDF and DOCX/);
    const big = new File(['x'], 'big.pdf');
    Object.defineProperty(big, 'size', { value: 11 * 1024 * 1024 });
    expect(validateFile(big)).toMatch(/exceeds/);
  });

  it('lists dropped files and flags invalid ones', async () => {
    localStorage.setItem(TOKEN_KEY, 't');
    mockGet({ '/auth/me': USER, '/notifications': { unread: 0, items: [] } });
    renderApp('/upload');
    const input = (await screen.findByTestId('file-input')) as HTMLInputElement;
    fireEvent.change(input, { target: { files: [new File(['%PDF'], 'good.pdf'), new File(['hi'], 'notes.txt')] } });
    expect(await screen.findByText('good.pdf')).toBeInTheDocument();
    expect(screen.getByText('notes.txt')).toBeInTheDocument();
    expect(screen.getByText('Only PDF and DOCX files are supported')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Upload 1 file$/ })).toBeEnabled();
  });
});

describe('matching results', () => {
  it('renders explainable assessment details', () => {
    render(<AssessmentPanel a={ASSESSMENT} />);
    expect(screen.getByText('Recommended for shortlist')).toBeInTheDocument();
    expect(screen.getAllByText('React').length).toBeGreaterThan(0);
    expect(screen.getByText('PostgreSQL · required')).toBeInTheDocument();
    expect(screen.getByText(/Covers 4 of 5 required skills/)).toBeInTheDocument();
    expect(screen.getByText('Employment dates could not be determined.')).toBeInTheDocument();
    expect(screen.getByText(/Built a React dashboard/)).toBeInTheDocument();
    expect(screen.getByLabelText('Match score 82.5')).toBeInTheDocument();
  });
});

describe('candidate profile', () => {
  it('shows profile sections and the job assessment', async () => {
    localStorage.setItem(TOKEN_KEY, 't');
    mockGet({
      '/auth/me': USER,
      '/candidates/5': {
        id: 5, full_name: 'Aarav Menon', email: 'aarav@example.com', skills: ['React'], created_at: '2026-11-01T10:00:00',
        profile: { headline: 'Senior Software Engineer', summary: 'Full-stack engineer.', skills: ['React', 'Node.js'], total_experience_years: 7, missing_fields: [],
          education: [{ degree: 'B.Tech Computer Science', institution: 'NIE', year: '2018' }],
          experience: [{ title: 'Senior Software Engineer', company: 'CloudNest Labs', period: 'Jan 2021 - Present', current: true, highlights: ['Led a team'] }],
          projects: [], certifications: ['AWS Certified Developer'], achievements: [] },
        resumes: [], assessment_history: [], communications: [], interviews: [],
        applications: [{ id: 3, candidate_id: 5, job_id: 1, status: 'awaiting_review', recommendation: 'strong_match', score: 82.5, assessment: ASSESSMENT,
          recommendation_summary: 'Aarav Menon - Recommended for shortlist', created_at: '', updated_at: '', job: { id: 1, title: 'Senior Full-Stack Engineer', status: 'open' } }],
      },
      '/approvals': { items: [{ id: 11, application_id: 3, approval_type: 'shortlist', status: 'pending', requested_by_agent: 'x', payload: {}, created_at: '' }] },
    });
    render(
      <MemoryRouter initialEntries={['/candidates/5']}>
        <AuthProvider><ToastProvider><Routes><Route path="/candidates/:id" element={<CandidateDetail />} /></Routes></ToastProvider></AuthProvider>
      </MemoryRouter>,
    );
    expect(await screen.findByRole('heading', { name: 'Aarav Menon' })).toBeInTheDocument();
    expect(screen.getByText('Senior Full-Stack Engineer')).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: 'Approve shortlist' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: 'Profile' }));
    expect(screen.getByText('CloudNest Labs', { exact: false })).toBeInTheDocument();
    expect(screen.getByText('B.Tech Computer Science')).toBeInTheDocument();
    expect(screen.getByText('AWS Certified Developer')).toBeInTheDocument();
  });
});
