import shutil

from littleq.workers.spec import WorkerSpec

CLAUDE_ARGS = (
    "-p",
    "--output-format",
    "text",
    "--permission-mode",
    "acceptEdits",
    "--no-session-persistence",
)

CLAUDE_DESCRIPTION = (
    "Claude Code CLI（非交互 -p 模式，权限模式 acceptEdits）：可读写文件、执行命令，"
    "适合编程与多步电脑任务"
)


def claude_worker_spec(command: str | None = None) -> WorkerSpec | None:
    resolved = command or shutil.which("claude")
    if not resolved:
        return None
    return WorkerSpec(
        name="claude",
        description=CLAUDE_DESCRIPTION,
        command=resolved,
        args=CLAUDE_ARGS,
        prompt_via_stdin=True,
    )


def default_workers() -> list[WorkerSpec]:
    spec = claude_worker_spec()
    return [spec] if spec else []
