from fastapi import FastAPI

from littleq import __version__
from littleq.agent.service import AgentService
from littleq.config import Settings
from littleq.server.ws import create_ws_router


def create_app(settings: Settings | None = None, agent: AgentService | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="LittleQ", version=__version__)
    app.state.settings = settings

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    app.include_router(create_ws_router(settings, agent))
    return app
