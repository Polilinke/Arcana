from intelligence.document_intelligence import extractive_summary, summarise_document


class FakeProvider:
    def __init__(self):
        self.calls = []

    def reply(self, prompt, history, memories):
        self.calls.append(prompt)
        return "A concise AI-generated summary of the document."


def sample_document():
    return {
        "id": 4,
        "name": "Biology Notes.pdf",
        "characters": 120,
        "content": (
            "Paramecium is a unicellular organism found in freshwater. "
            "It uses cilia for movement and to sweep food into the oral groove. "
            "Food is digested inside food vacuoles. The contractile vacuole helps regulate water."
        ),
        "truncated": False,
        "source_refs": ["Page 1"],
    }


def test_local_summary_works_without_provider_and_reports_privacy():
    result = summarise_document(sample_document(), provider=None, allow_cloud=False)
    assert result["method"] == "local-extractive"
    assert result["cloud_used"] is False
    assert "locally" in result["note"]
    assert result["summary"]


def test_cloud_summary_is_used_only_when_explicitly_enabled():
    provider = FakeProvider()
    result = summarise_document(sample_document(), provider=provider, allow_cloud=True)
    assert result["method"] == "cloud"
    assert result["cloud_used"] is True
    assert result["summary"] == "A concise AI-generated summary of the document."
    assert len(provider.calls) == 2


def test_extractive_summary_is_deterministic_and_bounded():
    text = " ".join([
        "Photosynthesis converts light energy into chemical energy in plants.",
        "Chlorophyll absorbs light, especially red and blue wavelengths.",
        "Carbon dioxide and water are used to produce glucose and oxygen.",
    ] * 10)
    first = extractive_summary(text, max_sentences=4)
    second = extractive_summary(text, max_sentences=4)
    assert first == second
    assert first.count("• ") <= 4


def test_cloud_provider_is_not_called_when_cloud_processing_is_disabled():
    provider = FakeProvider()
    result = summarise_document(sample_document(), provider=provider, allow_cloud=False)
    assert result["cloud_used"] is False
    assert provider.calls == []
