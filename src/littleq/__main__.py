import asyncio
import json

import uvicorn

from littleq.config import Settings
from littleq.logging_setup import build_log_config
from littleq.server.app import create_app


def main() -> None:
    settings = Settings()
    config = uvicorn.Config(
        create_app(settings),
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
        log_config=build_log_config(settings.log_level),
        access_log=False,
    )
    server = uvicorn.Server(config)

    async def serve() -> None:
        task = asyncio.create_task(server.serve())
        while not server.started and not task.done():
            await asyncio.sleep(0.01)
        if not server.started:
            await task
            raise SystemExit(1)
        ready = {
            "event": "ready",
            "host": settings.host,
            "port": settings.port,
            "token": settings.token,
        }
        print(json.dumps(ready), flush=True)
        await task

    asyncio.run(serve())


if __name__ == "__main__":
    main()
