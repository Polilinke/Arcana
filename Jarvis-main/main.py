"""Arcana: a small terminal assistant with local persistent memory."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from brain.assistant import Jarvis
from memory.store import MemoryStore
from providers.gemini import GeminiProvider

ROOT = Path(__file__).resolve().parent


def main() -> None:
    load_dotenv(ROOT / ".env")
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("Arcana: GEMINI_API_KEY is missing. Add it to .env before starting.")
        return
    store = MemoryStore(str(ROOT / "data" / "jarvis.db"))
    assistant = Jarvis(GeminiProvider(api_key), store)
    # The terminal session is a real conversation, so its history is scoped like any other chat.
    conversation_id = store.create_conversation("Terminal chat")
    print("Arcana is online. Type /help for commands, or /exit to shut down.")
    try:
        while True:
            try:
                message = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nArcana: Shutting down.")
                break
            if not message:
                continue
            reply, should_exit = assistant.respond(message, conversation_id)
            print(f"Arcana: {reply}")
            if should_exit:
                break
    finally:
        store.close()


if __name__ == "__main__":
    main()
