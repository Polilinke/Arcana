import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from music.providers import (
    AudiusProvider, MusicError, MusicService, QuotaTracker, TTLCache, YouTubeProvider,
)

YT_ITEMS = {"items": [{
    "id": {"videoId": "abc123"},
    "snippet": {"title": "Tom &amp; Jerry &#39;theme&#39;", "channelTitle": "Channel &quot;A&quot;",
                "thumbnails": {"medium": {"url": "https://i.ytimg.com/x.jpg"}}},
}]}


class FakeFetch:
    """Records each URL and replies from a queue of (status, body) responses."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.urls = []

    def __call__(self, url):
        self.urls.append(url)
        return self.responses.pop(0) if self.responses else (200, {"items": []})


class QuotaTests(unittest.TestCase):
    def test_quota_resets_on_new_pacific_day(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "quota.json"
            day = {"now": datetime(2026, 12, 25, 12, tzinfo=ZoneInfo("America/Los_Angeles"))}
            quota = QuotaTracker(path, clock=lambda: day["now"])
            quota.spend(9000)
            self.assertEqual(quota.snapshot()["used"], 9000)
            day["now"] += timedelta(days=1)
            self.assertEqual(quota.snapshot()["used"], 0)

    def test_quota_survives_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "quota.json"
            QuotaTracker(path).spend(250)
            self.assertEqual(QuotaTracker(path).snapshot()["used"], 250)


class CacheTests(unittest.TestCase):
    def test_entries_expire(self):
        now = {"t": 0.0}
        cache = TTLCache(ttl=10, clock=lambda: now["t"])
        cache.set("k", [1])
        self.assertEqual(cache.get("k"), [1])
        now["t"] = 11
        self.assertIsNone(cache.get("k"))

    def test_entries_survive_restart_when_persistent_path_is_configured(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "music-cache.json"
            now = {"t": 100.0}
            first = TTLCache(ttl=60, clock=lambda: now["t"], path=path)
            first.set("audius:artist", [{"id": "track-1"}])
            second = TTLCache(ttl=60, clock=lambda: now["t"], path=path)
            self.assertEqual(second.get("audius:artist"), [{"id": "track-1"}])


class YouTubeProviderTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.quota = QuotaTracker(Path(self._dir.name) / "q.json")
        self.cache = TTLCache()

    def tearDown(self):
        self._dir.cleanup()

    def test_search_maps_items_and_decodes_html(self):
        fetch = FakeFetch((200, YT_ITEMS))
        provider = YouTubeProvider("KEY", self.quota, self.cache, fetch)
        tracks = provider.search("tom and jerry")
        self.assertEqual(tracks[0]["id"], "abc123")
        self.assertEqual(tracks[0]["title"], "Tom & Jerry 'theme'")
        self.assertEqual(tracks[0]["artist"], 'Channel "A"')
        self.assertIn("key=KEY", fetch.urls[0])
        self.assertEqual(self.quota.snapshot()["used"], 100)

    def test_repeat_search_is_served_from_cache(self):
        fetch = FakeFetch((200, YT_ITEMS))
        provider = YouTubeProvider("KEY", self.quota, self.cache, fetch)
        provider.search("same query")
        provider.search("Same Query")
        self.assertEqual(len(fetch.urls), 1)
        self.assertEqual(self.quota.snapshot()["used"], 100)

    def test_short_query_is_rejected_before_any_request(self):
        fetch = FakeFetch()
        with self.assertRaises(MusicError) as caught:
            YouTubeProvider("KEY", self.quota, self.cache, fetch).search("ab")
        self.assertEqual(caught.exception.status, 400)
        self.assertEqual(fetch.urls, [])

    def test_quota_error_from_google_is_reported_with_code(self):
        body = {"error": {"message": "quotaExceeded", "errors": [{"reason": "quotaExceeded"}]}}
        provider = YouTubeProvider("KEY", self.quota, self.cache, FakeFetch((403, body)))
        with self.assertRaises(MusicError) as caught:
            provider.search("anything")
        self.assertEqual(caught.exception.code, "QUOTA_EXHAUSTED")
        self.assertEqual(caught.exception.status, 503)

    def test_local_quota_blocks_request_when_exhausted(self):
        self.quota.spend(9950)
        fetch = FakeFetch()
        with self.assertRaises(MusicError) as caught:
            YouTubeProvider("KEY", self.quota, self.cache, fetch).search("blocked search")
        self.assertEqual(caught.exception.code, "QUOTA_EXHAUSTED")
        self.assertEqual(fetch.urls, [])

    def test_popular_uses_cheap_quota_cost_and_validates_region(self):
        fetch = FakeFetch((200, {"items": [{"id": "v1", "snippet": {"title": "T", "channelTitle": "C"}}]}))
        provider = YouTubeProvider("KEY", self.quota, self.cache, fetch)
        provider.trending("bad region!")
        self.assertIn("regionCode=IN", fetch.urls[0])
        self.assertEqual(self.quota.snapshot()["used"], 1)


class AudiusProviderTests(unittest.TestCase):
    def test_failover_to_second_node(self):
        track = {"id": 7, "title": "Song", "user": {"name": "Artist"},
                 "artwork": {"480x480": "https://img/x.jpg"}, "duration": 200, "permalink": "/artist/song"}
        fetch = FakeFetch((503, {}), (200, {"data": [track]}))
        provider = AudiusProvider(TTLCache(), fetch)
        tracks = provider.search("song")
        self.assertEqual(tracks[0]["id"], "7")
        self.assertEqual(tracks[0]["permalink"], "https://audius.co/artist/song")
        self.assertEqual(tracks[0]["stream_url"], "https://api.audius.co/v1/tracks/7/stream?app_name=Arcana")
        self.assertTrue(fetch.urls[0].startswith("https://api.audius.co"))
        self.assertTrue(fetch.urls[1].startswith("https://discoveryprovider.audius.co"))

    def test_all_nodes_down_raises(self):
        fetch = FakeFetch((500, {}), (500, {}))
        with self.assertRaises(MusicError):
            AudiusProvider(TTLCache(), fetch).search("song")

    def test_related_tracks_uses_documented_related_endpoint(self):
        track = {"id": "related-1", "title": "Related", "user": {"name": "Artist"}}
        fetch = FakeFetch((200, {"data": [track]}))
        result = AudiusProvider(TTLCache(), fetch).related("seed-1", 12)
        self.assertEqual(result[0]["id"], "related-1")
        self.assertIn("/tracks/seed-1/related", fetch.urls[0])
        self.assertIn("limit=12", fetch.urls[0])


class MusicServiceTests(unittest.TestCase):
    def test_youtube_without_key_is_reported_not_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            service = MusicService("", Path(directory) / "q.json", fetch=FakeFetch())
            self.assertFalse(service.status()["sources"]["youtube"])
            with self.assertRaises(MusicError) as caught:
                service.search("youtube", "anything")
            self.assertEqual(caught.exception.code, "NOT_CONFIGURED")

    def test_unknown_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            service = MusicService("", Path(directory) / "q.json", fetch=FakeFetch())
            with self.assertRaises(MusicError):
                service.search("spotify", "anything")


if __name__ == "__main__":
    unittest.main()
