import asyncio
import os
import shutil
import uuid
from collections.abc import Iterable
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path

import psutil

from littleq.workers.spec import TaskRecord, TaskStatus, WorkerSpec

DEFAULT_WAIT_SECONDS = 120.0
TERMINATE_GRACE_SECONDS = 2.0


def build_argv(spec: WorkerSpec, prompt: str) -> list[str]:
    resolved = shutil.which(spec.command) or spec.command
    args = [
        arg.replace("{prompt}", prompt) if not spec.prompt_via_stdin else arg for arg in spec.args
    ]
    if os.name == "nt" and Path(resolved).suffix.lower() in {".cmd", ".bat"}:
        return ["cmd.exe", "/c", resolved, *args]
    return [resolved, *args]


async def terminate_process_tree(proc: asyncio.subprocess.Process) -> None:
    try:
        parent = psutil.Process(proc.pid)
    except psutil.NoSuchProcess:
        await proc.wait()
        return
    processes = [parent, *parent.children(recursive=True)]
    for process in processes:
        with suppress(psutil.NoSuchProcess, psutil.AccessDenied):
            process.terminate()
    _, alive = psutil.wait_procs(processes, timeout=TERMINATE_GRACE_SECONDS)
    for process in alive:
        with suppress(psutil.NoSuchProcess, psutil.AccessDenied):
            process.kill()
    await proc.wait()


def _now() -> str:
    return datetime.now(UTC).isoformat()


class WorkerManager:
    def __init__(
        self,
        workers: Iterable[WorkerSpec] = (),
        *,
        default_timeout_seconds: int = 600,
        max_output_chars: int = 8000,
        max_concurrent_tasks: int = 4,
    ) -> None:
        self._workers = {spec.name: spec for spec in workers}
        self._default_timeout_seconds = default_timeout_seconds
        self._max_output_chars = max_output_chars
        self._max_concurrent_tasks = max_concurrent_tasks
        self._tasks: dict[str, TaskRecord] = {}
        self._runners: dict[str, asyncio.Task[None]] = {}
        self._procs: dict[str, asyncio.subprocess.Process] = {}
        self._cancel_requested: set[str] = set()

    def list_workers(self) -> list[dict[str, object]]:
        return [
            {
                "name": spec.name,
                "description": spec.description,
                "available": self._worker_available(spec),
            }
            for spec in self._workers.values()
        ]

    def status(self, task_id: str) -> dict[str, object]:
        return self._require_task(task_id).to_dict()

    def active_count(self) -> int:
        return sum(1 for record in self._tasks.values() if record.status == TaskStatus.RUNNING)

    async def delegate(self, worker: str, task: str, cwd: str | None = None) -> dict[str, object]:
        spec = self._workers.get(worker)
        if spec is None:
            available = ", ".join(self._workers) or "none"
            raise ValueError(f"unknown worker: {worker} (available: {available})")
        prompt = task.strip()
        if not prompt:
            raise ValueError("task must not be empty")
        if not self._worker_available(spec):
            raise RuntimeError(f"worker command not found: {spec.command}")
        if self.active_count() >= self._max_concurrent_tasks:
            raise RuntimeError(f"too many running tasks (max {self._max_concurrent_tasks})")
        workdir = self._resolve_cwd(cwd)
        argv = build_argv(spec, prompt)
        task_id = f"t-{uuid.uuid4().hex[:8]}"
        record = TaskRecord(
            id=task_id,
            worker=worker,
            prompt=prompt,
            cwd=workdir,
            status=TaskStatus.RUNNING,
            started_at=_now(),
        )
        self._tasks[task_id] = record
        timeout = spec.timeout_seconds or self._default_timeout_seconds
        stdin_prompt = prompt if spec.prompt_via_stdin else None
        self._runners[task_id] = asyncio.create_task(
            self._run(task_id, argv, workdir, timeout, stdin_prompt)
        )
        return record.to_dict()

    async def wait(self, task_id: str, timeout_seconds: float | None = None) -> dict[str, object]:
        record = self._require_task(task_id)
        runner = self._runners.get(task_id)
        if runner is not None:
            max_wait = max(float(self._default_timeout_seconds) + 5.0, DEFAULT_WAIT_SECONDS)
            timeout = DEFAULT_WAIT_SECONDS if timeout_seconds is None else timeout_seconds
            timeout = max(0.0, min(float(timeout), max_wait))
            with suppress(TimeoutError):
                await asyncio.wait_for(asyncio.shield(runner), timeout=timeout)
        return record.to_dict()

    async def cancel(self, task_id: str) -> dict[str, object]:
        record = self._require_task(task_id)
        runner = self._runners.get(task_id)
        if runner is not None and not runner.done():
            self._cancel_requested.add(task_id)
            proc = self._procs.get(task_id)
            if proc is not None:
                await terminate_process_tree(proc)
            await asyncio.gather(runner, return_exceptions=True)
        return record.to_dict()

    async def _run(
        self,
        task_id: str,
        argv: list[str],
        cwd: str,
        timeout: float,
        stdin_prompt: str | None,
    ) -> None:
        record = self._tasks[task_id]
        proc: asyncio.subprocess.Process | None = None
        try:
            try:
                proc = await asyncio.create_subprocess_exec(
                    *argv,
                    cwd=cwd,
                    stdin=(
                        asyncio.subprocess.PIPE
                        if stdin_prompt is not None
                        else asyncio.subprocess.DEVNULL
                    ),
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
            except OSError as exc:
                record.status = TaskStatus.FAILED
                record.error = f"failed to start worker: {exc}"
                return
            self._procs[task_id] = proc
            if task_id in self._cancel_requested:
                await terminate_process_tree(proc)
                record.status = TaskStatus.CANCELLED
                record.error = "cancelled by user"
                return
            try:
                stdout, stderr = await asyncio.wait_for(
                    proc.communicate(
                        input=stdin_prompt.encode("utf-8") if stdin_prompt is not None else None
                    ),
                    timeout=timeout,
                )
            except TimeoutError:
                record.status = TaskStatus.TIMED_OUT
                record.error = f"worker timed out after {timeout} seconds"
                await terminate_process_tree(proc)
                return
            record.exit_code = proc.returncode
            record.output = self._tail(
                stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
            )
            record.stderr = self._tail(
                stderr.decode("utf-8", errors="replace").replace("\r\n", "\n")
            )
            if task_id in self._cancel_requested:
                record.status = TaskStatus.CANCELLED
                record.error = "cancelled by user"
            elif proc.returncode == 0:
                record.status = TaskStatus.SUCCEEDED
            else:
                record.status = TaskStatus.FAILED
                record.error = f"worker exited with code {proc.returncode}"
        except asyncio.CancelledError:
            record.status = TaskStatus.CANCELLED
            record.error = "cancelled"
            if proc is not None:
                await terminate_process_tree(proc)
            raise
        finally:
            record.finished_at = _now()
            self._procs.pop(task_id, None)
            self._runners.pop(task_id, None)
            self._cancel_requested.discard(task_id)

    def _require_task(self, task_id: str) -> TaskRecord:
        try:
            return self._tasks[task_id]
        except KeyError:
            raise KeyError(f"task not found: {task_id}") from None

    def _worker_available(self, spec: WorkerSpec) -> bool:
        return shutil.which(spec.command) is not None or Path(spec.command).is_file()

    def _resolve_cwd(self, cwd: str | None) -> str:
        if cwd is None:
            return str(Path.home())
        path = Path(cwd).expanduser().resolve()
        if not path.is_dir():
            raise ValueError(f"cwd is not an existing directory: {cwd}")
        return str(path)

    def _tail(self, text: str) -> str:
        if len(text) <= self._max_output_chars:
            return text
        return text[-self._max_output_chars :]
