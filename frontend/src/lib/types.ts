export type Role = 'admin' | 'recruiter' | 'viewer';

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  title?: string | null;
  is_active: boolean;
  notification_prefs: Record<string, boolean>;
  last_login_at?: string | null;
}

export interface Paged<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface Job {
  id: number;
  title: string;
  department?: string | null;
  location?: string | null;
  employment_type: string;
  description: string;
  required_skills: string[];
  preferred_skills: string[];
  min_experience_years: number;
  education_requirement?: string | null;
  status: 'open' | 'archived';
  created_at: string;
  applicant_count?: number;
  shortlisted_count?: number;
  pending_review_count?: number;
}

export interface Requirement {
  required_skills: string[];
  preferred_skills: string[];
  min_experience_years: number;
  education?: string | null;
  responsibilities: string[];
  summary?: string | null;
  updated_at?: string;
}

export interface Evidence {
  skill: string;
  type: string;
  excerpt?: string | null;
}

export interface Assessment {
  id: number;
  application_id: number;
  overall_score: number;
  required_coverage: number;
  preferred_coverage: number;
  experience_alignment: number;
  education_alignment: number;
  matched_required: string[];
  matched_preferred: string[];
  missing_required: string[];
  missing_preferred: string[];
  evidence: Evidence[];
  explanation: string;
  uncertainties: string[];
  recommendation: string;
  recommendation_label: string;
  scoring_weights: Record<string, number>;
  created_at: string;
  job_title?: string;
}

export interface CandidateBrief {
  id: number;
  full_name: string;
  email?: string | null;
  phone?: string | null;
  location?: string | null;
  headline?: string | null;
  skills: string[];
  total_experience_years?: number | null;
  created_at: string;
}

export interface Application {
  id: number;
  candidate_id: number;
  job_id: number;
  status: string;
  workflow_id?: string | null;
  workflow_stage?: string | null;
  recommendation?: string | null;
  recommendation_label?: string | null;
  recommendation_summary?: string | null;
  recruiter_notes?: string | null;
  score?: number | null;
  assessment?: Assessment | null;
  created_at: string;
  updated_at: string;
  candidate?: CandidateBrief;
  job?: { id: number; title: string; department?: string; status: string };
}

export interface Slot {
  start: string;
  end: string;
}

export interface Interview {
  id: number;
  application_id: number;
  status: 'proposed' | 'confirmed' | 'completed' | 'cancelled';
  proposed_slots: Slot[];
  scheduled_start?: string | null;
  scheduled_end?: string | null;
  duration_minutes: number;
  interviewer_name: string;
  interviewer_email?: string | null;
  mode: string;
  location?: string | null;
  notes?: string | null;
  feedback?: string | null;
  candidate?: { id: number; full_name: string; email?: string };
  job?: { id: number; title: string };
}

export interface Communication {
  id: number;
  application_id?: number | null;
  candidate_id?: number | null;
  comm_type: string;
  recipient?: string | null;
  subject: string;
  body: string;
  status: string;
  provider?: string | null;
  sent_at?: string | null;
  error?: string | null;
  created_at: string;
  candidate_name?: string | null;
  approval_id?: number | null;
}

export interface Approval {
  id: number;
  application_id: number;
  approval_type: 'shortlist' | 'interview' | 'communication';
  target_id?: number | null;
  status: string;
  requested_by_agent: string;
  summary?: string | null;
  payload: Record<string, any>;
  created_at: string;
  candidate?: { id: number; full_name: string };
  job?: { id: number; title: string };
}

export interface Execution {
  id: number;
  workflow_id: string;
  application_id?: number | null;
  agent_name: string;
  status: string;
  current_task?: string | null;
  summary?: string | null;
  tool_invocations: { tool: string; summary: string; args: Record<string, unknown>; at: string }[];
  engine: string;
  attempts: number;
  error?: string | null;
  started_at: string;
  finished_at?: string | null;
  duration_ms?: number | null;
}

export interface AgentEvent {
  id: number;
  execution_id?: number | null;
  workflow_id: string;
  agent_name: string;
  event_type: string;
  message: string;
  created_at: string;
}

export interface Resume {
  id: number;
  candidate_id?: number | null;
  original_filename: string;
  file_type: 'pdf' | 'docx';
  size_bytes: number;
  status: string;
  error?: string | null;
  workflow_id?: string | null;
  candidate_name?: string | null;
  created_at: string;
  raw_text?: string | null;
}
