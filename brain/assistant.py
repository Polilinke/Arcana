"""Commands and prompt assembly for the assistant."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from memory.store import MemoryStore

if TYPE_CHECKING:
    from providers.gemini import GeminiProvider


HELP = """Commands:
  /remember <fact>       save a long-term note
  /memories [search]     list saved notes, optionally filtered
  /forget <number>       delete a note by its displayed number
  /clear                 clear this conversation's short-term context
  /help                  show this message
  /exit                  shut down

Conversations are saved locally. Long-term memories are shared across conversations."""

MAX_AUTO_MEMORY_LENGTH = 120
AUTO_MEMORY_MARKERS = ("my name is ", "i am ", "i'm ", "i prefer ", "i like ", "i live in ")


class Jarvis:
    def __init__(self, provider: GeminiProvider, store: MemoryStore) -> None:
        self.provider = provider
        self.store = store
        self.auto_memory = True  # set from the Privacy settings

    def respond(self, message: str, conversation_id: int | None = None) -> tuple[str, bool]:
        command = message.strip()
        lower = command.lower()
        if lower in {"/exit", "exit", "quit"}:
            return "Shutting down.", True
        if lower == "/clear":
            self.store.clear_recent_history(conversation_id)
            return "This conversation's short-term context has been cleared. Long-term memories are unchanged.", False

        command_reply = self._command_reply(command, lower)
        if command_reply is not None:
            # Commands are part of the visible conversation, so keep them in its history.
            if conversation_id is not None:
                self.store.add_message("user", command, conversation_id)
                self.store.add_message("assistant", command_reply, conversation_id)
            return command_reply, False

        relevant_memories = self.store.search_memories(message, limit=8)
        recent_history = self.store.recent_history(limit=12, conversation_id=conversation_id)
        try:
            reply = self.provider.reply(message, recent_history, relevant_memories)
        except Exception:
            return "I couldn't reach Gemini. Check your connection and API key, then try again.", False

        self.store.add_message("user", message, conversation_id)
        self.store.add_message("assistant", reply, conversation_id)
        for fact in (self._facts_to_remember(message) if self.auto_memory else []):
            self.store.remember(fact, source="automatic")
        return reply, False

    def stream(self, message: str, conversation_id: int | None = None, save_user: bool = True):
        """Yield events for one turn: {"type": "delta", "text"}, then one final "done" or "error".

        The user's message is saved before the reply starts, so a failed reply keeps the question.
        With save_user=False (used by regenerate) the message already in history is reused.
        """
        command = message.strip()
        lower = command.lower()
        if lower in {"/exit", "exit", "quit"}:
            yield {"type": "done", "reply": "Shutting down.", "should_exit": True}
            return
        if lower == "/clear":
            self.store.clear_recent_history(conversation_id)
            yield {"type": "done", "reply": "This conversation's short-term context has been cleared. Long-term memories are unchanged.", "should_exit": False}
            return
        command_reply = self._command_reply(command, lower)
        if command_reply is not None:
            if conversation_id is not None and save_user:
                self.store.add_message("user", command, conversation_id)
                self.store.add_message("assistant", command_reply, conversation_id)
            yield {"type": "done", "reply": command_reply, "should_exit": False}
            return

        if save_user and conversation_id is not None:
            self.store.add_message("user", message, conversation_id)
        history = self.store.recent_history(limit=12, conversation_id=conversation_id)
        if history:
            history = history[:-1]  # the newest entry is this message itself, which the prompt includes separately
        relevant_memories = self.store.search_memories(message, limit=8)
        pieces: list[str] = []
        try:
            for piece in self.provider.stream_reply(message, history, relevant_memories):
                pieces.append(piece)
                yield {"type": "delta", "text": piece}
        except Exception:
            yield {"type": "error", "message": "I couldn't reach Gemini. Check your connection and API key, then try again."}
            return
        reply = "".join(pieces).strip() or "I didn't receive a usable response."
        if conversation_id is not None:
            self.store.add_message("assistant", reply, conversation_id)
        if save_user:
            for fact in (self._facts_to_remember(message) if self.auto_memory else []):
                self.store.remember(fact, source="automatic")
        yield {"type": "done", "reply": reply, "should_exit": False}

    def _command_reply(self, command: str, lower: str) -> str | None:
        """Return the reply for a memory or help command, or None if this is not a command."""
        if lower == "/help":
            return HELP
        if lower.startswith("/remember "):
            fact = command[len("/remember "):].strip()
            if not fact:
                return "Tell me what you would like me to remember."
            self.store.remember(fact, source="user")
            return "I'll remember that."
        if lower.startswith("/memories"):
            query = command[len("/memories"):].strip()
            memories = self.store.search_memories(query, limit=20)
            if not memories:
                return "I don't have any matching long-term memories yet."
            return "\n".join(f"{item.id}. {item.content}" for item in memories)
        if lower.startswith("/forget "):
            value = command[len("/forget "):].strip()
            try:
                memory_id = int(value)
            except ValueError:
                return "Use the number shown by /memories, for example: /forget 3"
            return "Forgot that memory." if self.store.forget(memory_id) else "I couldn't find that memory."
        return None

    @staticmethod
    def _facts_to_remember(message: str) -> list[str]:
        """Save only a short, declarative first sentence the user stated about themselves.

        Questions and long messages are never saved, so requests such as
        "I'm going to the shop, what should I buy?" do not become permanent memories.
        """
        text = " ".join(message.split())
        if "?" in text:
            return []
        first_sentence = re.split(r"[.!;\n]", text, maxsplit=1)[0].strip()
        if not first_sentence or len(first_sentence) > MAX_AUTO_MEMORY_LENGTH:
            return []
        if first_sentence.lower().startswith(AUTO_MEMORY_MARKERS) and len(first_sentence) > 5:
            return [first_sentence]
        return []
