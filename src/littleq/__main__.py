import json
import logging

import uvicorn

from littleq.config import Settings
from littleq.server.app import create_app


def main() -> None:
    settings = Settings()
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    ready = {
        "event": "ready",
        "host": settings.host,
        "port": settings.port,
        "token": settings.token,
    }
    print(json.dumps(ready), flush=True)
    uvicorn.run(
        create_app(settings),
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
