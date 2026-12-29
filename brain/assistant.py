"""Commands and prompt assembly for the assistant."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from memory.store import Memory, MemoryStore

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
MAX_HISTORY_MESSAGES = 16
MAX_HISTORY_CHARS = 10000
MAX_MEMORY_ITEMS = 8
MAX_MEMORY_CHARS = 2200
AUTO_MEMORY_MARKERS = (
    "i prefer ", "i like ", "i enjoy ", "i dislike ", "i don't like ",
    "my favourite ", "my favorite ",
)
AUTO_MEMORY_EXCLUSIONS = (
    "diagnos", "medication", "medicine", "address", "password", "bank",
    "religion", "politic", "sexual", "phone number", "email address",
)


class Jarvis:
    def __init__(self, provider: GeminiProvider, store: MemoryStore, research_client=None) -> None:
        self.provider = provider
        self.store = store
        self.research_client = research_client
        self.auto_memory = True  # set from the Privacy settings

    def _message_with_live_research(self, message: str) -> str:
        """Add bounded current web evidence only when the request calls for fresh facts."""
        from research.web import ResearchClient
        if not ResearchClient.is_current_info_request(message):
            return message
        if self.research_client is None:
            return (
                message + "\n\n<LIVE_WEB_RESEARCH>\n"
                "Live web search is not configured in this runtime. Do not claim to have checked current sources "
                "or invent current developments. Clearly state that live search is unavailable.\n"
                "</LIVE_WEB_RESEARCH>"
            )
        try:
            evidence = self.research_client.research(message)
        except Exception as exc:
            evidence = (
                "Live web search failed. Do not present current claims as verified. "
                f"Search error category: {type(exc).__name__}."
            )
        return message + "\n\n<LIVE_WEB_RESEARCH>\n" + evidence + "\n</LIVE_WEB_RESEARCH>"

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

        relevant_memories = self._relevant_memories(message)
        recent_history = self._bounded_history(
            self.store.recent_history(limit=MAX_HISTORY_MESSAGES, conversation_id=conversation_id)
        )
        try:
            provider_message = self._message_with_live_research(message)
            reply = self.provider.reply(provider_message, recent_history, relevant_memories)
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
        history = self.store.recent_history(limit=MAX_HISTORY_MESSAGES, conversation_id=conversation_id)
        if history:
            history = history[:-1]  # the newest entry is this message itself, which the prompt includes separately
        history = self._bounded_history(history)
        relevant_memories = self._relevant_memories(message)
        pieces: list[str] = []
        try:
            provider_message = self._message_with_live_research(message)
            for piece in self.provider.stream_reply(provider_message, history, relevant_memories):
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

    @staticmethod
    def _bounded_history(history: list[tuple[str, str]]) -> list[tuple[str, str]]:
        """Keep the newest turns within a predictable prompt-size budget."""
        remaining = MAX_HISTORY_CHARS
        selected: list[tuple[str, str]] = []
        for role, content in reversed(history):
            if remaining <= 0:
                break
            text = content.strip()
            if len(text) > remaining:
                if not selected:
                    text = text[-remaining:]
                else:
                    break
            selected.append((role, text))
            remaining -= len(text)
        return list(reversed(selected))

    def _relevant_memories(self, message: str) -> list[Memory]:
        """Retrieve ranked memories but cap their combined size before sending to a provider."""
        selected: list[Memory] = []
        remaining = MAX_MEMORY_CHARS
        for item in self.store.search_memories(message, limit=MAX_MEMORY_ITEMS):
            if remaining <= 0:
                break
            content = item.content.strip()
            if len(content) > remaining:
                content = content[:remaining]
            if content:
                selected.append(Memory(item.id, content, item.created_at, item.tags))
                remaining -= len(content)
        # Cross-chat recall: retrieve a few matching messages without mixing whole histories.
        try:
            from memory.intelligence import MemoryIntelligence
            for item in MemoryIntelligence(self.store).search_conversations(message, limit=3):
                if remaining <= 0: break
                excerpt = 'Prior conversation ' + item['title'] + ': ' + item['role'] + ': ' + item['content']
                excerpt = excerpt[:remaining]
                selected.append(Memory(-int(item['id']), excerpt, item['created_at'], 'conversation-recall'))
                remaining -= len(excerpt)
        except Exception:
            pass
        # Local document retrieval: only matching passages are added to the model context.
        try:
            rows = self.store.connection.execute('PRAGMA database_list').fetchall()
            db_path = next((row[2] for row in rows if row[1] == 'main'), '')
            if db_path:
                from memory.knowledge import KnowledgeLibrary
                library = KnowledgeLibrary(db_path)
                try:
                    for item in library.search(message, limit=3):
                        if remaining <= 0: break
                        excerpt = 'Knowledge source ' + item['document'] + ', passage ' + str(item['ordinal'] + 1) + ': ' + item['text']
                        excerpt = excerpt[:remaining]
                        selected.append(Memory(-int(item['chunk_id']), excerpt, '', 'knowledge-source'))
                        remaining -= len(excerpt)
                finally:
                    library.close()
        except Exception:
            pass
        return selected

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
        """Auto-save only short, low-risk preference statements, never identity or location claims."""
        text = " ".join(message.split())
        if "?" in text:
            return []
        first_sentence = re.split(r"[.!;\n]", text, maxsplit=1)[0].strip()
        lowered = first_sentence.lower()
        if not first_sentence or len(first_sentence) > MAX_AUTO_MEMORY_LENGTH:
            return []
        if any(term in lowered for term in AUTO_MEMORY_EXCLUSIONS):
            return []
        if lowered.startswith(AUTO_MEMORY_MARKERS) and len(first_sentence) > 5:
            return [first_sentence]
        return []
