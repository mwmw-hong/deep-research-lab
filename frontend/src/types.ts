export type Budget = 'light' | 'medium' | 'deep';
export type JobState = 'queued' | 'running' | 'completed' | 'failed';
export type EventStatus = 'pending' | 'running' | 'completed' | 'failed' | 'skipped';

export interface ClarificationAnswer {
  clarifying_question: string;
  user_guidance: string;
}

export interface ResearchEvent {
  id: number;
  stage: string;
  status: EventStatus;
  message: string;
  payload: Record<string, unknown>;
  timestamp: string;
}

export interface Finding {
  url: string;
  status: 'processed' | 'failed' | 'skipped';
  reason?: string;
  summary?: string;
  relevant_facts?: string[];
  interesting_anecdotes?: string[];
  additional_topics_to_explore?: string[];
}

export interface ProcessedSourceGroup {
  subtopic: string;
  findings: Finding[];
}

export interface ResearchResult {
  research_request: string;
  budget: Budget;
  clarifying_questions_and_answers: ClarificationAnswer[];
  topics: string[];
  sources: Array<{ subtopic: string; urls: string[] }>;
  processed_sources: ProcessedSourceGroup[];
  report: string;
  draft_report: string;
}

export interface JobStatusResponse {
  job_id: string;
  status: JobState;
  events: ResearchEvent[];
  result: ResearchResult | null;
  error: string | null;
}
