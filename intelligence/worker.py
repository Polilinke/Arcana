"""Single-concurrency background executor for Arcana's persisted task queue.

The queue lives in the existing SQLite database, so the foreground service and
the optional logon worker can safely compete to claim work. A task is claimed
with a conditional database update and is never blindly replayed after a crash.
"""
from __future__ import annotations

import threading
import time
from typing import Any, Callable


class TaskWorker:
    def __init__(
        self,
        manager: Any,
        execute: Callable[[str], Any],
        poll_interval: float = 2.0,
    ) -> None:
        self.manager = manager
        self.execute = execute
        self.poll_interval = max(0.5, min(float(poll_interval), 30.0))
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="arcana-task-worker", daemon=True
        )
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        thread = self._thread
        if thread and thread.is_alive():
            thread.join(max(0.0, timeout))
        if thread and not thread.is_alive():
            self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                task_id = self.manager.claim_next_queued()
                if task_id:
                    try:
                        self.execute(task_id)
                    except Exception as exc:
                        try:
                            self.manager.run_state(
                                task_id, "failed",
                                f"Background worker error: {str(exc)[:900]}",
                            )
                        except Exception:
                            pass
                    continue
            except Exception:
                # A transient SQLite lock or service error must not kill the worker.
                pass
            self._stop.wait(self.poll_interval)
