# backend/realtime.py
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import WebSocket


class RealtimeHub:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._clients.add(ws)

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.discard(ws)

    async def broadcast(self, event: dict[str, Any]) -> None:
        async with self._lock:
            clients = list(self._clients)
        if not clients:
            return
        
        # Send to all connected clients
        async def _send(client: WebSocket) -> None:
            try:
                await client.send_json(event)
            except Exception:
                await self.disconnect(client)

        await asyncio.gather(*[_send(c) for c in clients], return_exceptions=True)


hub = RealtimeHub()