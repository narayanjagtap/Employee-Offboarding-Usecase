"""In-process pub/sub that feeds the Control Centre's Server-Sent Events stream. Safe to publish from worker threads."""
from __future__ import annotations

import asyncio
import json
import threading
from typing import Any


class Bus:
    def __init__(self) -> None:
        self._subs: set[asyncio.Queue] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._lock = threading.Lock()

    def bind(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        with self._lock:
            self._subs.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        with self._lock:
            self._subs.discard(q)

    def publish(self, kind: str, data: Any) -> None:
        if self._loop is None:
            return
        msg = json.dumps({"kind": kind, "data": data}, default=str)
        with self._lock:
            subs = list(self._subs)
        for q in subs:
            try:
                self._loop.call_soon_threadsafe(self._put, q, msg)
            except RuntimeError:  # loop closed
                pass

    @staticmethod
    def _put(q: asyncio.Queue, msg: str) -> None:
        if q.full():
            try:
                q.get_nowait()
            except asyncio.QueueEmpty:
                pass
        q.put_nowait(msg)


bus = Bus()
