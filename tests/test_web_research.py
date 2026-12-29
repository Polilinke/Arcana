from pathlib import Path

from brain.assistant import Jarvis
from memory.store import MemoryStore
from research.web import ResearchClient, SearchResult, _SearchParser


def test_current_information_detection_is_selective():
    assert ResearchClient.is_current_info_request("What is the latest diplomatic news?")
    assert ResearchClient.is_current_info_request("Search the web for recent policy updates")
    assert ResearchClient.is_current_info_request("Search online for the latest announcements")
    assert ResearchClient.is_current_info_request("What happened today?")
    assert not ResearchClient.is_current_info_request("Explain how photosynthesis works")
    assert not ResearchClient.is_current_info_request("What is the Pythagorean theorem?")
    assert not ResearchClient.is_current_info_request("Explain electric current in a circuit.")


def test_duckduckgo_result_parser_extracts_title_url_and_snippet():
    html = """
    <div class="result">
      <a class="result__a" href="https://example.org/story">Example headline</a>
      <a class="result__snippet">A short factual description.</a>
    </div>
    """
    parser = _SearchParser()
    parser.feed(html)
    parser.close()
    assert parser.results == [{
        "title": "Example headline",
        "url": "https://example.org/story",
        "snippet": "A short factual description.",
    }]


def test_research_brief_includes_multiple_sources_and_citation_numbers(monkeypatch):
    client = ResearchClient()
    monkeypatch.setattr(client, "search", lambda query: [
        SearchResult("Source One", "https://one.example/news", "First source snippet"),
        SearchResult("Source Two", "https://two.example/news", "Second source snippet"),
    ])
    monkeypatch.setattr(client, "_fetch_page_details", lambda url: {
        "text": "Extracted article text.", "published_at": "2026-12-29"
    })
    brief = client.research("latest policy changes")
    assert "[1] Source One" in brief
    assert "[2] Source Two" in brief
    assert "https://one.example/news" in brief
    assert "Extracted article text." in brief


class StubProvider:
    def __init__(self):
        self.messages = []

    def reply(self, message, history, memories):
        self.messages.append(message)
        return "A cited answer [1]."

    def stream_reply(self, message, history, memories):
        self.messages.append(message)
        yield "A cited "
        yield "answer [1]."


class StubResearch:
    def __init__(self):
        self.queries = []

    def research(self, query):
        self.queries.append(query)
        return "LIVE WEB RESEARCH RESULTS\\n[1] Official source\\nURL: https://example.org"


def test_jarvis_adds_live_research_for_current_questions_only(tmp_path):
    store = MemoryStore(str(Path(tmp_path) / "jarvis.db"))
    provider = StubProvider()
    research = StubResearch()
    assistant = Jarvis(provider, store, research_client=research)
    try:
        reply, _ = assistant.respond("What is the latest policy update?")
        assert reply == "A cited answer [1]."
        assert len(research.queries) == 1
        assert "LIVE WEB RESEARCH RESULTS" in provider.messages[-1]

        assistant.respond("Explain photosynthesis.")
        assert len(research.queries) == 1
        assert "LIVE_WEB_RESEARCH" not in provider.messages[-1]
    finally:
        store.close()


def test_jarvis_streaming_uses_live_research(tmp_path):
    store = MemoryStore(str(Path(tmp_path) / "jarvis.db"))
    provider = StubProvider()
    research = StubResearch()
    assistant = Jarvis(provider, store, research_client=research)
    try:
        events = list(assistant.stream("What happened today?"))
        assert events[-1]["type"] == "done"
        assert "A cited answer [1]." == events[-1]["reply"]
        assert "LIVE WEB RESEARCH RESULTS" in provider.messages[-1]
    finally:
        store.close()
