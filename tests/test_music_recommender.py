from music.recommender import rank_candidates, recommendation_queries


def track(ident, artist, title, source="audius"):
    return {"id": ident, "source": source, "artist": artist, "title": title, "thumbnail": ""}


def test_recommender_excludes_tracks_already_played_or_saved():
    history = [track("old", "Nova", "Quiet Skies")]
    saved = [track("saved", "Nova", "Blue Hour")]
    candidates = [track("old", "Nova", "Quiet Skies"), track("saved", "Nova", "Blue Hour"),
                  track("new", "Nova", "Quiet Morning")]
    result = rank_candidates(history, saved, candidates)
    assert [item["id"] for item in result] == ["new"]


def test_recommender_prioritises_familiar_artists_and_explains_result():
    history = [track("one", "Nova", "Quiet Skies")]
    candidates = [track("a", "Nova", "Another Day"), track("b", "Other", "Unrelated Metal Song")]
    result = rank_candidates(history, [], candidates)
    assert result[0]["artist"] == "Nova"
    assert result[0]["recommendation_reason"]


def test_recommender_diversifies_artist_results():
    history = [track(str(i), "Nova", f"Song {i}") for i in range(8)]
    candidates = [track(f"n{i}", "Nova", f"New Song {i}") for i in range(6)]
    candidates += [track("other", "Other", "New Song")]
    result = rank_candidates(history, [], candidates, limit=10)
    assert sum(item["artist"] == "Nova" for item in result) <= 3


def test_recommendation_queries_uses_saved_and_recent_artists():
    history = [track("a", "Nova", "One"), track("b", "Nova", "Two")]
    saved = [track("c", "Other", "Three")]
    queries = recommendation_queries(history, saved)
    assert "Nova" in queries
    assert "Other" in queries



def test_explicit_feedback_excludes_disliked_tracks_and_boosts_liked_artists():
    history = [track("played", "Nova", "Quiet Skies")]
    feedback = [
        {**track("liked", "Other", "Soft Horizons"), "vote": 1},
        {**track("disliked", "Nope", "Loud Noise"), "vote": -1},
    ]
    candidates = [
        track("liked", "Other", "Soft Horizons"),
        track("disliked", "Nope", "Loud Noise"),
        track("new-other", "Other", "Another Horizon"),
        track("new-nope", "Nope", "Another Noise"),
    ]
    result = rank_candidates(history, [], candidates, feedback=feedback)
    assert all(item["id"] not in {"liked", "disliked"} for item in result)
    assert result[0]["artist"] == "Other"
