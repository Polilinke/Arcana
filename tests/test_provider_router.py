import unittest
from providers.router import ProviderRouter

class StubProvider:
    def __init__(self, result=None, error=False, pieces=None):
        self.result, self.error, self.pieces = result, error, pieces or []
        self.response_style = "Balanced"
    def reply(self, message, history, memories):
        if self.error: raise RuntimeError("provider unavailable")
        return self.result
    def stream_reply(self, message, history, memories):
        if self.error: raise RuntimeError("provider unavailable")
        yield from self.pieces

class ProviderRouterTests(unittest.TestCase):
    def test_reply_uses_fallback_after_primary_failure(self):
        router = ProviderRouter(StubProvider(error=True), StubProvider(result="fallback"))
        self.assertEqual(router.reply("hi", [], []), "fallback")
    def test_stream_falls_back_before_any_output(self):
        router = ProviderRouter(StubProvider(error=True), StubProvider(pieces=["fallback"]))
        self.assertEqual(list(router.stream_reply("hi", [], [])), ["fallback"])
    def test_stream_never_mixes_partial_answers(self):
        class PartialFailure(StubProvider):
            def stream_reply(self, message, history, memories):
                yield "partial"
                raise RuntimeError("connection dropped")
        router = ProviderRouter(PartialFailure(), StubProvider(pieces=["fallback"]))
        with self.assertRaises(RuntimeError):
            list(router.stream_reply("hi", [], []))
    def test_response_style_is_shared(self):
        first, second = StubProvider(), StubProvider()
        router = ProviderRouter(first, second)
        router.response_style = "Concise"
        self.assertEqual(first.response_style, "Concise")
        self.assertEqual(second.response_style, "Concise")

if __name__ == "__main__":
    unittest.main()
