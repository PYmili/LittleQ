import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from littleq import __version__
from littleq.agent.factory import create_agent
from littleq.agent.service import AgentService
from littleq.config import Settings
from littleq.server.ws import create_ws_router

logger = logging.getLogger(__name__)

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def create_app(settings: Settings | None = None, agent: AgentService | None = None) -> FastAPI:
    settings = settings or Settings()
    agent_service = agent or create_agent(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        shutdown = getattr(app.state.agent, "shutdown", None)
        if callable(shutdown):
            with suppress(Exception):
                await shutdown()

    app = FastAPI(title="LittleQ", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    app.state.agent = agent_service

    @app.middleware("http")
    async def add_security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response

    @app.get("/")
    async def root() -> RedirectResponse:
        return RedirectResponse(url="/ui/", status_code=307)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    app.include_router(create_ws_router(settings, agent_service))
    app.mount("/ui", StaticFiles(directory=WEB_DIR, html=True), name="web-ui")
    return app
