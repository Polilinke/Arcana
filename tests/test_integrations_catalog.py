from integrations.catalog import list_integrations


def test_official_catalog_contains_the_selected_services():
    items = list_integrations()
    names = {item["name"] for item in items}
    assert names == {
        "Gmail", "Google Calendar", "Google Drive", "Google Docs",
        "Google Sheets", "Google Tasks", "YouTube", "Outlook",
        "OneDrive", "Microsoft To Do", "Last.fm", "MusicBrainz",
        "ListenBrainz", "Gemini", "Groq", "Wikipedia", "GitHub",
        "Notion", "Discord",
    }


def test_catalog_ids_are_unique_and_entries_explain_auth_and_free_access():
    items = list_integrations()
    ids = [item["id"] for item in items]
    assert len(ids) == len(set(ids))
    for item in items:
        assert item["auth"]
        assert item["free_access"]
        assert item["status"] in {"existing", "partial", "planned"}
