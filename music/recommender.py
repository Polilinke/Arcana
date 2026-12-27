"""CPU-first personalised music recommendations for Arcana.

Uses implicit listening/saved signals, recency decay, artist affinity and title
similarity. If a cached SentenceTransformers model is explicitly configured,
semantic similarity is blended in; no model is downloaded automatically.
"""
from __future__ import annotations

import math
import os
import re
import threading
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

_MODEL_CACHE: dict[str, Any] = {}
_MODEL_LOCK = threading.Lock()


def _tokens(value: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]{2,}", (value or "").lower())
            if word not in {"official", "audio", "video", "lyrics", "music", "topic"}}


def _age_weight(value: str, now: datetime) -> float:
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        days = max(0.0, (now - stamp.astimezone(timezone.utc)).total_seconds() / 86400)
        return math.exp(-days / 18.0)
    except (ValueError, TypeError, AttributeError):
        return 0.35


def _semantic_scores(history: list[dict[str, Any]], candidates: list[dict[str, Any]]) -> dict[str, float]:
    model_path = os.getenv("ARCANA_RECOMMENDER_MODEL", "").strip()
    if not model_path:
        return {}
    try:
        from sentence_transformers import SentenceTransformer
        import numpy as np
        with _MODEL_LOCK:
            model = _MODEL_CACHE.get(model_path)
            if model is None:
                model = SentenceTransformer(model_path, local_files_only=True)
                _MODEL_CACHE.clear()
                _MODEL_CACHE[model_path] = model
        profile = [f"{x.get('artist', '')} — {x.get('title', '')}" for x in history[:40]]
        items = [f"{x.get('artist', '')} — {x.get('title', '')}" for x in candidates]
        if not profile or not items:
            return {}
        vectors = model.encode(profile + items, normalize_embeddings=True, show_progress_bar=False)
        user_vector = np.mean(vectors[:len(profile)], axis=0)
        user_vector = user_vector / max(float(np.linalg.norm(user_vector)), 1e-9)
        scores = np.dot(vectors[len(profile):], user_vector)
        return {f"{x.get('source')}:{x.get('id')}": float(score) for x, score in zip(candidates, scores)}
    except Exception:
        return {}


def rank_candidates(history: list[dict[str, Any]], saved: list[dict[str, Any]],
                    candidates: list[dict[str, Any]], limit: int = 24,
                    feedback: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Rank unseen candidates and attach transparent reasons and component scores."""
    now = datetime.now(timezone.utc)
    artist_affinity: dict[str, float] = defaultdict(float)
    token_affinity: dict[str, float] = defaultdict(float)
    seen: set[str] = set()
    profile = history[:100]
    for item in profile:
        artist = str(item.get("artist", "")).strip().casefold()
        weight = _age_weight(str(item.get("played_at", "")), now)
        if artist:
            artist_affinity[artist] += weight
        for token in _tokens(str(item.get("title", ""))):
            token_affinity[token] += weight
        seen.add(f"{item.get('source')}:{item.get('id')}")
    for item in saved:
        artist = str(item.get("artist", "")).strip().casefold()
        if artist:
            artist_affinity[artist] += 2.2
        for token in _tokens(str(item.get("title", ""))):
            token_affinity[token] += 1.6
        seen.add(f"{item.get('source')}:{item.get('id')}")
    disliked: dict[str, int] = defaultdict(int)
    positive_profile: list[dict[str, Any]] = []
    for item in feedback or []:
        key = f"{item.get('source')}:{item.get('id')}"
        artist = str(item.get("artist", "")).strip().casefold()
        vote = int(item.get("vote", 0))
        seen.add(key)
        if vote < 0:
            if artist:
                disliked[artist] += 1
        elif vote > 0:
            positive_profile.append(item)
            if artist:
                artist_affinity[artist] += 3.0
            for token in _tokens(str(item.get("title", ""))):
                token_affinity[token] += 2.0
    semantic = _semantic_scores(profile + saved[:20] + positive_profile[:20], candidates)
    max_artist = max(artist_affinity.values(), default=1.0)
    max_token = max(token_affinity.values(), default=1.0)
    ranked = []
    for track in candidates:
        key = f"{track.get('source')}:{track.get('id')}"
        if key in seen or not track.get("id"):
            continue
        artist = str(track.get("artist", "")).strip().casefold()
        artist_score = min(1.0, artist_affinity.get(artist, 0.0) / max(max_artist, 1.0))
        tokens = _tokens(str(track.get("title", "")))
        token_score = (sum(token_affinity.get(t, 0.0) for t in tokens) /
                       max(1.0, len(tokens) * max_token)) if tokens else 0.0
        semantic_score = max(0.0, min(1.0, (semantic.get(key, 0.0) + 1.0) / 2.0)) if semantic else 0.0
        score = (0.50 * artist_score + 0.30 * token_score + 0.20 * semantic_score) if semantic else (0.62 * artist_score + 0.38 * token_score)
        score -= min(0.35, 0.12 * disliked.get(artist, 0))
        if score <= 0:
            continue
        reasons = []
        if artist_score >= 0.45:
            reasons.append("artist affinity")
        if token_score >= 0.25:
            reasons.append("similar track themes")
        if semantic and semantic_score >= 0.65:
            reasons.append("semantic similarity")
        ranked.append({**track, "recommendation_score": round(score, 4),
                       "recommendation_reason": ", ".join(reasons) or "related to your listening history"})
    ranked.sort(key=lambda item: (-item["recommendation_score"], str(item.get("artist", "")).casefold()))
    # Light artist diversification prevents one artist from filling the entire row.
    result, counts = [], defaultdict(int)
    for item in ranked:
        artist = str(item.get("artist", "")).casefold()
        if counts[artist] >= 3:
            continue
        counts[artist] += 1
        result.append(item)
        if len(result) >= max(1, min(limit, 40)):
            break
    return result


def recommendation_queries(history: list[dict[str, Any]], saved: list[dict[str, Any]]) -> list[str]:
    weights: dict[str, float] = defaultdict(float)
    for item in history[:60]:
        artist = " ".join(str(item.get("artist", "")).split())
        if artist:
            weights[artist] += _age_weight(str(item.get("played_at", "")), datetime.now(timezone.utc))
    for item in saved[:30]:
        artist = " ".join(str(item.get("artist", "")).split())
        if artist:
            weights[artist] += 2.0
    return [artist for artist, _ in sorted(weights.items(), key=lambda pair: -pair[1])[:4]]
