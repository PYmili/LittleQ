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
from littleq.memory.store import MemoryStore
from littleq.server.memory_api import create_memory_router
from littleq.server.ws import create_ws_router

logger = logging.getLogger(__name__)

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def create_app(
    settings: Settings | None = None,
    agent: AgentService | None = None,
    memory_store: MemoryStore | None = None,
) -> FastAPI:
    settings = settings or Settings()
    store = memory_store or MemoryStore(settings.memory_db_path)
    agent_service = agent or create_agent(settings, memory_store=store)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            yield
        finally:
            shutdown = getattr(app.state.agent, "shutdown", None)
            if callable(shutdown):
                with suppress(Exception):
                    await shutdown()
            with suppress(Exception):
                app.state.memory_store.close()

    app = FastAPI(title="LittleQ", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    app.state.agent = agent_service
    app.state.memory_store = store

    @app.middleware("http")
    async def add_security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.get("/")
    async def root() -> RedirectResponse:
        return RedirectResponse(url="/ui/", status_code=307)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    app.include_router(create_ws_router(settings, agent_service))
    app.include_router(create_memory_router(settings, store))
    app.mount("/ui", StaticFiles(directory=WEB_DIR, html=True), name="web-ui")
    return app
