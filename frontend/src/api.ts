import type { Budget, ClarificationAnswer, JobStatusResponse, ResearchEvent } from './types';

const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed with status ${response.status}`);
  }

  return response.json() as Promise<T>;
}

export function clarifyResearch(researchRequest: string, numberOfQuestions = 3) {
  return request<{ clarifying_questions: string[] }>('/api/research/clarify', {
    method: 'POST',
    body: JSON.stringify({ research_request: researchRequest, number_of_questions: numberOfQuestions }),
  });
}

export function startResearch(
  researchRequest: string,
  budget: Budget,
  answers: ClarificationAnswer[],
) {
  return request<{ job_id: string; status: string }>('/api/research/run', {
    method: 'POST',
    body: JSON.stringify({
      research_request: researchRequest,
      budget,
      clarifying_questions_and_answers: answers,
    }),
  });
}

export function getResearchJob(jobId: string) {
  return request<JobStatusResponse>(`/api/research/${jobId}`);
}

export function subscribeToEvents(
  jobId: string,
  onEvent: (event: ResearchEvent) => void,
  onDone: () => void,
  onError: (error: Error) => void,
) {
  const source = new EventSource(`${API_BASE}/api/research/${jobId}/events`);

  source.onmessage = (message) => {
    onEvent(JSON.parse(message.data) as ResearchEvent);
  };

  source.addEventListener('done', () => {
    source.close();
    onDone();
  });

  source.onerror = () => {
    source.close();
    onError(new Error('Lost connection to the research event stream.'));
  };

  return () => source.close();
}
