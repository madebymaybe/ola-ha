from __future__ import annotations

import argparse
import asyncio
import logging

import uvicorn

from .api import create_app
from .collector import Collector
from .state import StateStore


async def serve(args: argparse.Namespace) -> None:
    state = StateStore()
    collector = Collector(args.scooter, state)
    collector_task = asyncio.create_task(collector.run())
    config = uvicorn.Config(
        create_app(state, args.api_key),
        host=args.listen,
        port=args.port,
        log_level=args.log_level,
    )
    server = uvicorn.Server(config)
    try:
        await server.serve()
    except asyncio.CancelledError:
        # Uvicorn cancels the application task during Ctrl+C while an aio
        # gRPC stream may still be waiting on its next packet.
        pass
    finally:
        await collector.stop()
        collector_task.cancel()
        await asyncio.gather(collector_task, return_exceptions=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scooter", required=True)
    parser.add_argument("--api-key", required=True)
    parser.add_argument("--listen", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--log-level", default="info")
    args = parser.parse_args()
    if not args.api_key.strip():
        parser.error("--api-key must be non-empty; an unauthenticated gateway exposes vehicle telemetry")
    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.INFO))
    try:
        asyncio.run(serve(args))
    except KeyboardInterrupt:
        # asyncio.run may surface the cancellation as KeyboardInterrupt on
        # Python 3.14 after Uvicorn has already completed shutdown.
        pass


if __name__ == "__main__":
    main()
