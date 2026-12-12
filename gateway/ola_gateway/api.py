from __future__ import annotations

import asyncio
import json
from typing import AsyncIterator

from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse

from .state import StateStore


def create_app(state: StateStore, api_key: str) -> FastAPI:
    if not api_key or not api_key.strip():
        raise ValueError(
            "An API key is required: an empty key would expose vehicle telemetry "
            "without authentication."
        )
    app = FastAPI(title="Ola HA Telemetry Gateway", version="0.2.0")

    def authorize(key: str | None) -> None:
        if api_key and key != api_key:
            raise HTTPException(status_code=401, detail="invalid API key")

    @app.get("/api/v1/health")
    async def health() -> dict:
        current = state.get()
        return {"ok": True, "connected": current["connected"]}

    @app.get("/api/v1/state")
    async def current(x_api_key: str | None = Header(default=None)) -> dict:
        authorize(x_api_key)
        return state.get()

    @app.get("/api/v1/stream")
    async def stream(x_api_key: str | None = Header(default=None)) -> StreamingResponse:
        authorize(x_api_key)

        async def events() -> AsyncIterator[str]:
            while True:
                yield f"data: {json.dumps(state.get())}\n\n"
                await asyncio.sleep(1)

        return StreamingResponse(events(), media_type="text/event-stream")

    @app.websocket("/api/v1/ws")
    async def websocket(socket: WebSocket) -> None:
        if api_key and socket.query_params.get("api_key") != api_key:
            await socket.close(code=4401)
            return
        await socket.accept()
        try:
            while True:
                await socket.send_json(state.get())
                await asyncio.sleep(1)
        except (WebSocketDisconnect, asyncio.CancelledError):
            return

    return app
