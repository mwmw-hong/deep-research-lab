import { FormEvent, useRef, useState } from 'react';
import { clarifyResearch, getResearchJob, startResearch, subscribeToEvents } from './api';
import type { Budget, ClarificationAnswer, Finding, JobState, ResearchEvent, ResearchResult } from './types';

const budgetCopy: Record<Budget, { label: string; detail: string }> = {
  light: { label: 'Light survey', detail: 'Fast pass with 3 subtopics and fewer sources.' },
  medium: { label: 'Field report', detail: 'Balanced depth for a portfolio demo.' },
  deep: { label: 'Archive dive', detail: 'More sources and broader topic coverage.' },
};

const samplePrompt = 'Compare how three cities are adapting their waterfronts for climate resilience, with citations.';

function App() {
  const [researchRequest, setResearchRequest] = useState(samplePrompt);
  const [budget, setBudget] = useState<Budget>('medium');
  const [questions, setQuestions] = useState<string[]>([]);
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [events, setEvents] = useState<ResearchEvent[]>([]);
  const [jobId, setJobId] = useState<string | null>(null);
  const [jobStatus, setJobStatus] = useState<JobState>('queued');
  const [result, setResult] = useState<ResearchResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isClarifying, setIsClarifying] = useState(false);
  const [isRunning, setIsRunning] = useState(false);
  const closeStream = useRef<(() => void) | null>(null);

  async function handleClarify(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setResult(null);
    setEvents([]);
    setIsClarifying(true);

    try {
      const response = await clarifyResearch(researchRequest);
      setQuestions(response.clarifying_questions);
      setAnswers({});
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not generate clarifying questions.');
    } finally {
      setIsClarifying(false);
    }
  }

  async function handleStartResearch() {
    setError(null);
    setResult(null);
    setEvents([]);
    setIsRunning(true);

    const clarificationAnswers: ClarificationAnswer[] = questions.map((question, index) => ({
      clarifying_question: question,
      user_guidance: answers[index] || 'No additional guidance provided.',
    }));

    try {
      const response = await startResearch(researchRequest, budget, clarificationAnswers);
      setJobId(response.job_id);
      setJobStatus('running');

      closeStream.current?.();
      closeStream.current = subscribeToEvents(
        response.job_id,
        (nextEvent) => setEvents((current) => [...current, nextEvent]),
        async () => {
          const job = await getResearchJob(response.job_id);
          setJobStatus(job.status);
          setResult(job.result);
          setError(job.error);
          setIsRunning(false);
        },
        (streamError) => {
          setError(streamError.message);
          setIsRunning(false);
        },
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start research.');
      setIsRunning(false);
    }
  }

  const sourceCount = result?.processed_sources.reduce((count, group) => count + group.findings.length, 0) ?? 0;

  return (
    <main className="app-shell">
      <section className="hero-panel">
        <div className="hero-copy">
          <p className="eyebrow">DSPy portfolio build</p>
          <h1>Deep Research Lab</h1>
          <p className="hero-text">
            A research agent interface that asks better questions, maps the work, reads sources, and returns a cited report you can audit.
          </p>
        </div>
        <div className="signal-card" aria-label="Workflow summary">
          <span>workflow</span>
          <strong>Clarify {'->'} Plan {'->'} Gather {'->'} Process {'->'} Synthesize {'->'} Cite</strong>
        </div>
      </section>

      <section className="workspace-grid">
        <div className="control-panel paper-panel">
          <form onSubmit={handleClarify}>
            <label htmlFor="request">Research brief</label>
            <textarea
              id="request"
              value={researchRequest}
              onChange={(event) => setResearchRequest(event.target.value)}
              rows={7}
              minLength={8}
            />

            <fieldset className="budget-grid">
              <legend>Depth</legend>
              {(['light', 'medium', 'deep'] as Budget[]).map((option) => (
                <button
                  type="button"
                  key={option}
                  className={`budget-card ${budget === option ? 'active' : ''}`}
                  onClick={() => setBudget(option)}
                >
                  <span>{budgetCopy[option].label}</span>
                  <small>{budgetCopy[option].detail}</small>
                </button>
              ))}
            </fieldset>

            <button className="primary-action" disabled={isClarifying || isRunning} type="submit">
              {isClarifying ? 'Drafting questions...' : 'Generate clarifying questions'}
            </button>
          </form>

          {questions.length > 0 && (
            <div className="question-stack">
              <div className="section-heading">
                <span>clarify</span>
                <h2>Answer what matters</h2>
              </div>
              {questions.map((question, index) => (
                <label className="question-card" key={question}>
                  <span>{question}</span>
                  <input
                    value={answers[index] ?? ''}
                    onChange={(event) => setAnswers((current) => ({ ...current, [index]: event.target.value }))}
                    placeholder="Add guidance or leave blank"
                  />
                </label>
              ))}
              <button className="primary-action amber" disabled={isRunning} onClick={handleStartResearch} type="button">
                {isRunning ? 'Researching...' : 'Run research workflow'}
              </button>
            </div>
          )}

          {error && <div className="error-box">{error}</div>}
        </div>

        <aside className="map-panel paper-panel">
          <div className="section-heading">
            <span>{jobId ? `job ${jobId.slice(0, 8)}` : 'standby'}</span>
            <h2>Research trace</h2>
          </div>
          <ProgressRail events={events} status={jobStatus} />
        </aside>
      </section>

      {result && (
        <section className="results-grid">
          <article className="report-panel paper-panel">
            <div className="section-heading">
              <span>{result.topics.length} topics / {sourceCount} source notes</span>
              <h2>Cited report</h2>
            </div>
            <ReportRenderer markdown={result.report} />
          </article>
          <SourceInspector groups={result.processed_sources} />
        </section>
      )}
    </main>
  );
}

function ProgressRail({ events, status }: { events: ResearchEvent[]; status: JobState }) {
  if (events.length === 0) {
    return <p className="quiet">Progress events will appear here once a job starts.</p>;
  }

  return (
    <ol className="progress-rail" aria-label={`Research status: ${status}`}>
      {events.map((event) => (
        <li className={`event ${event.status}`} key={event.id}>
          <span className="event-stage">{event.stage}</span>
          <p>{event.message}</p>
        </li>
      ))}
    </ol>
  );
}

function ReportRenderer({ markdown }: { markdown: string }) {
  return (
    <div className="report-body">
      {markdown.split('\n').map((line, index) => {
        const trimmed = line.trim();
        if (!trimmed) return <br key={index} />;
        if (trimmed.startsWith('### ')) return <h4 key={index}>{renderInline(trimmed.slice(4))}</h4>;
        if (trimmed.startsWith('## ')) return <h3 key={index}>{renderInline(trimmed.slice(3))}</h3>;
        if (trimmed.startsWith('# ')) return <h2 key={index}>{renderInline(trimmed.slice(2))}</h2>;
        if (trimmed.startsWith('- ')) return <p className="bullet-line" key={index}>{renderInline(trimmed)}</p>;
        return <p key={index}>{renderInline(trimmed)}</p>;
      })}
    </div>
  );
}

function renderInline(text: string) {
  const pieces = text.split(/(\[[^\]]+\]\([^)]+\))/g);
  return pieces.map((piece, index) => {
    const citation = piece.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
    if (!citation) return <span key={index}>{piece}</span>;
    return (
      <a className="citation" href={citation[2]} key={index} target="_blank" rel="noreferrer">
        {citation[1]}
      </a>
    );
  });
}

function SourceInspector({ groups }: { groups: Array<{ subtopic: string; findings: Finding[] }> }) {
  return (
    <aside className="source-panel paper-panel">
      <div className="section-heading">
        <span>evidence</span>
        <h2>Source ledger</h2>
      </div>
      {groups.map((group) => (
        <section className="source-group" key={group.subtopic}>
          <h3>{group.subtopic}</h3>
          {group.findings.map((finding) => (
            <article className={`source-card ${finding.status}`} key={`${group.subtopic}-${finding.url}`}>
              <a href={finding.url} target="_blank" rel="noreferrer">{new URL(finding.url).hostname}</a>
              <span>{finding.status}</span>
              {finding.summary && <p>{finding.summary}</p>}
              {finding.reason && <p>{finding.reason}</p>}
            </article>
          ))}
        </section>
      ))}
    </aside>
  );
}

export default App;
