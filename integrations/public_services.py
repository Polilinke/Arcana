"""First-party adapters for public/free service APIs."""
from __future__ import annotations
from urllib.parse import quote
from integrations.http import get_json

def wikipedia_search(query: str, limit: int = 8) -> dict:
    query = query.strip()
    if not query or len(query) > 200: raise ValueError("Enter a search query up to 200 characters.")
    return get_json("https://en.wikipedia.org/w/api.php", params={
        "action":"query","list":"search","srsearch":query,"srlimit":max(1,min(limit,10)),
        "format":"json","formatversion":2
    })

def wikipedia_summary(title: str) -> dict:
    title = title.strip()
    if not title or len(title) > 200: raise ValueError("Enter an article title up to 200 characters.")
    return get_json("https://en.wikipedia.org/api/rest_v1/page/summary/" + quote(title, safe=""))

def musicbrainz_search(entity: str, query: str, limit: int = 10) -> dict:
    if entity not in {"artist","recording","release","release-group","work"}:
        raise ValueError("Unsupported MusicBrainz search type.")
    query = query.strip()
    if not query or len(query) > 200: raise ValueError("Enter a search query up to 200 characters.")
    return get_json(f"https://musicbrainz.org/ws/2/{entity}/", params={
        "query":query,"fmt":"json","limit":max(1,min(limit,25))
    })

def listenbrainz_user_listens(username: str, count: int = 25) -> dict:
    username = username.strip()
    if not username or len(username) > 80: raise ValueError("Enter a valid ListenBrainz username.")
    return get_json(f"https://api.listenbrainz.org/1/user/{quote(username, safe='')}/listens",
                    params={"count":max(1,min(count,100))})

def listenbrainz_recommendations(username: str) -> dict:
    username = username.strip()
    if not username or len(username) > 80: raise ValueError("Enter a valid ListenBrainz username.")
    return get_json(f"https://api.listenbrainz.org/1/cf/recommendation/user/{quote(username, safe='')}/recording")
