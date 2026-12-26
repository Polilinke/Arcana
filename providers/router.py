"""Primary/fallback routing shared by all chat providers."""
from __future__ import annotations
from typing import Iterator

class ProviderRouter:
    def __init__(self, primary, fallback=None) -> None:
        self.primary = primary
        self.fallback = fallback

    @property
    def response_style(self) -> str:
        return getattr(self.primary, "response_style", "Balanced")

    @response_style.setter
    def response_style(self, value: str) -> None:
        self.primary.response_style = value
        if self.fallback is not None:
            self.fallback.response_style = value

    def reply(self, message, history, memories) -> str:
        try:
            return self.primary.reply(message, history, memories)
        except Exception:
            if self.fallback is None:
                raise
            return self.fallback.reply(message, history, memories)

    def stream_reply(self, message, history, memories) -> Iterator[str]:
        emitted = False
        try:
            for piece in self.primary.stream_reply(message, history, memories):
                if piece:
                    emitted = True
                    yield piece
            return
        except Exception:
            # Never splice two providers' partial answers together.
            if emitted or self.fallback is None:
                raise
        yield from self.fallback.stream_reply(message, history, memories)

    def status(self) -> dict:
        return {"primary": type(self.primary).__name__,
                "fallback": type(self.fallback).__name__ if self.fallback is not None else None,
                "fallback_enabled": self.fallback is not None}
