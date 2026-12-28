from dataclasses import dataclass
from enum import StrEnum


class TaskStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"


TERMINAL_STATUSES = frozenset(
    {
        TaskStatus.SUCCEEDED,
        TaskStatus.FAILED,
        TaskStatus.TIMED_OUT,
        TaskStatus.CANCELLED,
    }
)


@dataclass(frozen=True)
class WorkerSpec:
    name: str
    description: str
    command: str
    args: tuple[str, ...] = ()
    prompt_via_stdin: bool = False
    timeout_seconds: int | None = None


@dataclass
class TaskRecord:
    id: str
    worker: str
    prompt: str
    cwd: str
    status: TaskStatus
    started_at: str
    session_id: str | None = None
    finished_at: str | None = None
    exit_code: int | None = None
    output: str = ""
    stderr: str = ""
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "task_id": self.id,
            "worker": self.worker,
            "status": self.status.value,
            "cwd": self.cwd,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "exit_code": self.exit_code,
            "output": self.output,
            "stderr": self.stderr,
            "error": self.error,
        }
