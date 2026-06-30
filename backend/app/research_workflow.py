from __future__ import annotations

from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

import dspy
from tavily import TavilyClient

from .config import Settings
from .models import ClarificationAnswer


BUDGETS = {
    "light": {"max_subtopics": 3, "num_sources": 2, "max_search_iters": 3},
    "medium": {"max_subtopics": 5, "num_sources": 3, "max_search_iters": 5},
    "deep": {"max_subtopics": 7, "num_sources": 5, "max_search_iters": 8},
}


ProgressCallback = Callable[[str, str, str, dict[str, Any] | None], None]


class ClarifyingSignature(dspy.Signature):
    """Generate practical clarifying questions before starting research."""

    research_request: str = dspy.InputField(desc="The user's research request")
    number_of_questions: int = dspy.InputField(desc="How many questions to ask")
    clarifying_questions: list[str] = dspy.OutputField(desc="Questions that improve scope, audience, or emphasis")


class ProcessSource(dspy.Signature):
    """Extract useful, source-grounded research notes from a webpage."""

    research_task: str = dspy.InputField(desc="The overall research task")
    research_subtask: str = dspy.InputField(desc="The subtopic this source should inform")
    url: str = dspy.InputField(desc="The source URL")
    page_content: dict = dspy.InputField(desc="Extracted webpage content and metadata")

    summary: str = dspy.OutputField(desc="A concise source summary focused on the task")
    relevant_facts: list[str] = dspy.OutputField(desc="Specific facts that support the research task")
    interesting_anecdotes: list[str] = dspy.OutputField(desc="Details that could make the report more memorable")
    additional_topics_to_explore: list[str] = dspy.OutputField(desc="Follow-up questions or gaps found in this source")


class Annotator(dspy.Signature):
    """Add inline citations to claims in a research report using processed sources."""

    final_report: str = dspy.InputField(desc="The uncited report")
    processed_sources: list[dict] = dspy.InputField(desc="Source summaries, facts, and URLs")
    annotated_report: str = dspy.OutputField(desc="The report with inline markdown citations")


class DeepResearchWorkflow:
    def __init__(self, settings: Settings) -> None:
        settings.validate_runtime()
        self.settings = settings
        self.tavily = TavilyClient(api_key=settings.tavily_api_key)
        self._configure_lm()

        self.clarifier = dspy.Predict(ClarifyingSignature)
        self.planner = dspy.Predict(
            "research_request: str, clarifying_questions_and_answers, max_number_of_sub_topics: int -> topics_to_research: list[str]"
        )
        self.processor = dspy.Predict(ProcessSource)
        self.synthesizer = dspy.ChainOfThought(
            "research_request: str, clarifying_questions_and_answers, subtopic_research: list[dict] -> final_report: str"
        )
        self.annotator = dspy.Predict(Annotator)

    def _configure_lm(self) -> None:
        lm = dspy.LM(
            self.settings.openai_model,
            api_key=self.settings.openai_api_key,
            max_tokens=12000,
        )
        dspy.configure(lm=lm)

    def internet_search(self, query: str, max_results: int = 5) -> dict[str, Any]:
        """Run a web search and return relevant search results."""
        return self.tavily.search(query=query, max_results=max_results, topic="general")

    def read_webpage(self, url: str) -> dict[str, Any]:
        """Extract readable text and metadata from a webpage URL."""
        return self.tavily.extract(url)

    def clarify(self, research_request: str, number_of_questions: int) -> list[str]:
        result = self.clarifier(
            research_request=research_request,
            number_of_questions=number_of_questions,
        )
        return [str(question).strip() for question in result.clarifying_questions if str(question).strip()]

    def run(
        self,
        research_request: str,
        budget_name: str,
        clarifying_questions_and_answers: list[ClarificationAnswer],
        emit: ProgressCallback,
    ) -> dict[str, Any]:
        budget = BUDGETS[budget_name]
        q_and_a = [answer.model_dump() for answer in clarifying_questions_and_answers]

        emit("plan", "running", "Breaking the request into research subtopics.", None)
        topics = self.planner(
            research_request=research_request,
            clarifying_questions_and_answers=q_and_a,
            max_number_of_sub_topics=budget["max_subtopics"],
        ).topics_to_research
        topics = [str(topic).strip() for topic in topics if str(topic).strip()][: budget["max_subtopics"]]
        emit("plan", "completed", f"Planned {len(topics)} subtopics.", {"topics": topics})

        emit("gather", "running", "Finding sources for each subtopic.", None)
        gatherer = dspy.ReAct(
            "research_request: str, subtopic_to_research: str, num_sources: int -> relevant_urls_to_investigate: list[str]",
            tools=[self.internet_search],
            max_iters=budget["max_search_iters"],
        )

        subtopics_with_sources: list[dict[str, Any]] = []
        seen_urls: set[str] = set()
        for topic in topics:
            result = gatherer(
                research_request=research_request,
                subtopic_to_research=topic,
                num_sources=budget["num_sources"],
            )
            urls = self._clean_urls(result.relevant_urls_to_investigate, seen_urls, budget["num_sources"])
            subtopics_with_sources.append({"subtopic": topic, "urls": urls})
            emit("gather", "running", f"Found {len(urls)} sources for {topic}.", {"subtopic": topic, "urls": urls})
        emit("gather", "completed", "Source gathering complete.", {"sources": subtopics_with_sources})

        emit("process", "running", "Reading sources and extracting structured notes.", None)
        processed_sources: list[dict[str, Any]] = []
        for subtopic_source in subtopics_with_sources:
            subtopic = subtopic_source["subtopic"]
            subtopic_findings = {"subtopic": subtopic, "findings": []}
            for url in subtopic_source["urls"]:
                if self._is_pdf(url):
                    skipped = {"url": url, "status": "skipped", "reason": "PDF extraction is disabled in this demo."}
                    subtopic_findings["findings"].append(skipped)
                    emit("process", "skipped", f"Skipped PDF source: {url}", skipped)
                    continue

                try:
                    page_content = self.read_webpage(url)
                    result = self.processor(
                        research_task=research_request,
                        research_subtask=subtopic,
                        url=url,
                        page_content=page_content,
                    )
                    finding = {
                        "url": url,
                        "status": "processed",
                        "summary": result.summary,
                        "relevant_facts": result.relevant_facts,
                        "interesting_anecdotes": result.interesting_anecdotes,
                        "additional_topics_to_explore": result.additional_topics_to_explore,
                    }
                    subtopic_findings["findings"].append(finding)
                    emit("process", "running", f"Processed {url}", {"url": url, "subtopic": subtopic})
                except Exception as exc:
                    failed = {"url": url, "status": "failed", "reason": str(exc)}
                    subtopic_findings["findings"].append(failed)
                    emit("process", "failed", f"Could not process {url}", failed)
            processed_sources.append(subtopic_findings)
        emit("process", "completed", "Source processing complete.", None)

        emit("synthesize", "running", "Writing the research report from processed notes.", None)
        final_report = self.synthesizer(
            research_request=research_request,
            clarifying_questions_and_answers=q_and_a,
            subtopic_research=processed_sources,
        ).final_report
        emit("synthesize", "completed", "Draft report complete.", None)

        emit("annotate", "running", "Adding inline citations from processed sources.", None)
        annotated_report = self.annotator(
            final_report=final_report,
            processed_sources=processed_sources,
        ).annotated_report
        emit("annotate", "completed", "Cited report complete.", None)

        return {
            "research_request": research_request,
            "budget": budget_name,
            "clarifying_questions_and_answers": q_and_a,
            "topics": topics,
            "sources": subtopics_with_sources,
            "processed_sources": processed_sources,
            "report": annotated_report,
            "draft_report": final_report,
        }

    def _clean_urls(self, urls: Any, seen_urls: set[str], limit: int) -> list[str]:
        cleaned: list[str] = []
        for value in urls or []:
            url = str(value).strip().strip("'\"")
            parsed = urlparse(url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                continue
            normalized = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
            if parsed.query:
                normalized = f"{normalized}?{parsed.query}"
            if normalized in seen_urls:
                continue
            seen_urls.add(normalized)
            cleaned.append(normalized)
            if len(cleaned) >= limit:
                break
        return cleaned

    def _is_pdf(self, url: str) -> bool:
        return urlparse(url).path.lower().endswith(".pdf")
