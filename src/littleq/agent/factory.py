from typing import Any

from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai_compatible import OpenAICompatibleProvider

from littleq.agent.manager import ManagerAgent
from littleq.agent.service import AgentService
from littleq.agent.team import AgentTeam, build_agent_team
from littleq.config import Settings, parse_mcp_args
from littleq.memory.store import MemoryStore
from littleq.workers.cli import default_workers
from littleq.workers.manager import WorkerManager


def build_model(settings: Settings) -> Any:
    provider = OpenAICompatibleProvider(
        "littleq",
        base_url=settings.ai_base_url,
        api_key=settings.ai_api_key,
    )
    return OpenAIChatModel(settings.ai_model, provider=provider)


def create_manager_agent(
    settings: Settings,
    *,
    model: Any | None = None,
    worker_manager: WorkerManager | None = None,
    team: AgentTeam | None = None,
    memory_store: MemoryStore | None = None,
) -> ManagerAgent:
    if model is None:
        if not settings.ai_api_key or settings.ai_api_key == "your-api-key":
            raise ValueError("LITTLEQ_AI_API_KEY must be configured to start Manager Agent")
        model = build_model(settings)
    manager = worker_manager or WorkerManager(
        default_workers(
            permission_mode=settings.claude_permission_mode,
            max_budget_usd=settings.claude_max_budget_usd,
        ),
        default_timeout_seconds=settings.worker_timeout_seconds,
        max_output_chars=settings.max_output_chars,
        max_concurrent_tasks=settings.max_worker_tasks,
    )
    if team is None:
        team = build_agent_team(
            model,
            include_chrome_mcp=settings.chrome_devtools_mcp_enabled,
            chrome_mcp_command=settings.chrome_devtools_mcp_command,
            chrome_mcp_args=parse_mcp_args(settings.chrome_devtools_mcp_args),
        )
    if memory_store is None:
        memory_store = MemoryStore(settings.memory_db_path)
    return ManagerAgent(
        model,
        manager,
        team=team,
        max_output_chars=settings.max_output_chars,
        max_requests=settings.agent_max_requests,
        memory_store=memory_store,
    )


def create_agent(
    settings: Settings,
    *,
    memory_store: MemoryStore | None = None,
) -> AgentService:
    return create_manager_agent(settings, memory_store=memory_store)
