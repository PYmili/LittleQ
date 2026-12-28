import shutil

from littleq.workers.spec import WorkerSpec

CLAUDE_DESCRIPTION = (
    "Claude Code CLI（非交互 -p 模式）：在权限模式下读写/编辑文件并完成编程任务；"
    "需要额外授权的工具会被自动拒绝而不会阻塞"
)


def claude_worker_spec(
    command: str | None = None,
    *,
    permission_mode: str = "acceptEdits",
    max_budget_usd: float = 5.0,
) -> WorkerSpec | None:
    resolved = command or shutil.which("claude")
    if not resolved:
        return None
    args = [
        "-p",
        "--output-format",
        "text",
        "--permission-mode",
        permission_mode,
        "--permission-prompts",
        "none",
        "--no-session-persistence",
    ]
    if max_budget_usd > 0:
        args.extend(["--max-budget-usd", f"{max_budget_usd:g}"])
    return WorkerSpec(
        name="claude",
        description=CLAUDE_DESCRIPTION,
        command=resolved,
        args=tuple(args),
        prompt_via_stdin=True,
    )


def default_workers(
    *,
    permission_mode: str = "acceptEdits",
    max_budget_usd: float = 5.0,
) -> list[WorkerSpec]:
    spec = claude_worker_spec(
        permission_mode=permission_mode,
        max_budget_usd=max_budget_usd,
    )
    return [spec] if spec else []
