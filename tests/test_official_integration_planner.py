from intelligence.task_engine import deterministic_plan, validate_plan


def test_deterministic_plan_routes_wikipedia_search_to_official_integration():
    steps = deterministic_plan("search Wikipedia for synaptic transmission")
    assert len(steps) == 1
    assert steps[0]["tool"] == "integrations.wikipedia_search"
    assert steps[0]["arguments"] == {"query": "synaptic transmission"}


def test_deterministic_plan_routes_gmail_read_to_official_integration():
    steps = deterministic_plan("check my Gmail")
    assert any(step["tool"] == "integrations.google_gmail_search" for step in steps)


def test_deterministic_plan_routes_github_search_to_official_integration():
    steps = deterministic_plan("search GitHub for tauri desktop assistant")
    assert any(step["tool"] == "integrations.github_search" for step in steps)
    assert all(step["tool"] != "windows.search_files" for step in steps)


def test_integration_tools_are_allowlisted_and_arguments_are_strict():
    plan = [{"tool":"integrations.musicbrainz_search","title":"Search music metadata",
             "arguments":{"entity":"recording","query":"Debussy Clair de Lune"}}]
    assert validate_plan(plan)[0]["tool"] == "integrations.musicbrainz_search"


def test_integration_tool_rejects_unexpected_arguments():
    plan = [{"tool":"integrations.wikipedia_search","title":"Search Wikipedia",
             "arguments":{"query":"neuron","unsafe":True}}]
    try:
        validate_plan(plan)
        assert False, "Unexpected integration arguments must be rejected."
    except ValueError:
        pass
