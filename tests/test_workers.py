import asyncio
import os
import sys
import time
from pathlib import Path

import psutil
import pytest

from littleq.workers.cli import claude_worker_spec
from littleq.workers.manager import WorkerManager, build_argv, is_sensitive_env_key
from littleq.workers.spec import WorkerSpec

FAKE_WORKER = """
import os
import sys
import time


def main():
    args = sys.argv[1:]
    mode = args[0] if args else ""
    if mode == "echo":
        print("echo:" + args[1], flush=True)
    elif mode == "stdin":
        print("stdin:" + sys.stdin.read(), flush=True)
    elif mode == "fail":
        print("oops", file=sys.stderr, flush=True)
        sys.exit(3)
    elif mode == "env":
        print("LITTLEQ=" + ("yes" if os.environ.get("LITTLEQ_AUTH_TOKEN") else "no"), flush=True)
        print("GITHUB=" + ("yes" if os.environ.get("GITHUB_TOKEN") else "no"), flush=True)
    elif mode == "sleep":
        time.sleep(60)
    elif mode == "sleeppid":
        with open(args[1], "w", encoding="utf-8") as fh:
            fh.write(str(os.getpid()))
        time.sleep(60)
    else:
        print("unknown mode", file=sys.stderr, flush=True)
        sys.exit(2)


if __name__ == "__main__":
    main()
"""


@pytest.fixture
def fake_script(workdir: Path) -> Path:
    path = workdir / "fake_worker.py"
    path.write_text(FAKE_WORKER, encoding="utf-8")
    return path


def _spec(
    script: Path,
    name: str,
    mode: str,
    *,
    prompt_via_stdin: bool = False,
    timeout_seconds: int | None = None,
) -> WorkerSpec:
    args = (str(script), mode) if prompt_via_stdin else (str(script), mode, "{prompt}")
    return WorkerSpec(
        name=name,
        description="fake worker",
        command=sys.executable,
        args=args,
        prompt_via_stdin=prompt_via_stdin,
        timeout_seconds=timeout_seconds,
    )


def test_list_workers_reports_availability(fake_script):
    manager = WorkerManager(
        [
            _spec(fake_script, "fake", "echo"),
            WorkerSpec(name="missing", description="x", command="definitely-not-a-real-cmd-xyz"),
        ]
    )
    workers = {worker["name"]: worker for worker in manager.list_workers()}
    assert workers["fake"]["available"] is True
    assert workers["missing"]["available"] is False


def test_delegate_and_wait_with_prompt_argument(fake_script, workdir):
    async def run():
        manager = WorkerManager([_spec(fake_script, "fake", "echo")])
        record = await manager.delegate("fake", "hello world", cwd=str(workdir))
        assert record["status"] == "running"
        assert manager.active_count() == 1

        result = await manager.wait(str(record["task_id"]), timeout_seconds=10)
        assert result["status"] == "succeeded"
        assert result["exit_code"] == 0
        assert "echo:hello world" in result["output"]
        assert result["finished_at"]
        assert manager.active_count() == 0

    asyncio.run(run())


def test_delegate_with_prompt_via_stdin(fake_script, workdir):
    async def run():
        manager = WorkerManager(
            [_spec(fake_script, "stdin-worker", "stdin", prompt_via_stdin=True)]
        )
        record = await manager.delegate("stdin-worker", "line1\nline2", cwd=str(workdir))
        result = await manager.wait(str(record["task_id"]), timeout_seconds=10)
        assert result["status"] == "succeeded"
        assert "stdin:line1" in result["output"]
        assert "line2" in result["output"]

    asyncio.run(run())


def test_failed_worker_captures_stderr_and_exit_code(fake_script, workdir):
    async def run():
        manager = WorkerManager([_spec(fake_script, "fail", "fail")])
        record = await manager.delegate("fail", "task", cwd=str(workdir))
        result = await manager.wait(str(record["task_id"]), timeout_seconds=10)
        assert result["status"] == "failed"
        assert result["exit_code"] == 3
        assert "oops" in result["stderr"]
        assert "code 3" in str(result["error"])

    asyncio.run(run())


def test_worker_timeout_marks_timed_out(fake_script, workdir):
    async def run():
        manager = WorkerManager([_spec(fake_script, "sleep", "sleep")], default_timeout_seconds=0.3)
        record = await manager.delegate("sleep", "task", cwd=str(workdir))
        started = time.perf_counter()
        result = await manager.wait(str(record["task_id"]), timeout_seconds=10)
        assert result["status"] == "timed_out"
        assert "timed out" in str(result["error"])
        assert manager.active_count() == 0
        assert time.perf_counter() - started < 5

    asyncio.run(run())


def test_cancel_terminates_worker_process(fake_script, workdir):
    pid_file = workdir / "worker.pid"

    async def run():
        sleeper = WorkerManager([_spec(fake_script, "sleep", "sleep")], default_timeout_seconds=30)
        record = await sleeper.delegate("sleep", "task", cwd=str(workdir))
        await asyncio.sleep(0.2)
        result = await sleeper.cancel(str(record["task_id"]))
        assert result["status"] == "cancelled"

        pid_spec = WorkerSpec(
            name="pid",
            description="pid worker",
            command=sys.executable,
            args=(str(fake_script), "sleeppid", str(pid_file)),
        )
        pid_manager = WorkerManager([pid_spec], default_timeout_seconds=30)
        record = await pid_manager.delegate("pid", "task", cwd=str(workdir))
        for _ in range(100):
            if pid_file.exists() and pid_file.read_text(encoding="utf-8").strip():
                break
            await asyncio.sleep(0.05)
        pid = int(pid_file.read_text(encoding="utf-8").strip())
        assert psutil.pid_exists(pid)
        result = await pid_manager.cancel(str(record["task_id"]))
        assert result["status"] == "cancelled"
        await asyncio.sleep(0.1)
        assert not psutil.pid_exists(pid)

    asyncio.run(run())


def test_delegate_validation_errors(fake_script, workdir):
    async def run():
        manager = WorkerManager([_spec(fake_script, "fake", "echo")], max_concurrent_tasks=1)
        with pytest.raises(ValueError):
            await manager.delegate("unknown", "task")
        with pytest.raises(ValueError):
            await manager.delegate("fake", "   ")
        with pytest.raises(ValueError):
            await manager.delegate("fake", "task", cwd=str(workdir / "missing"))
        with pytest.raises(KeyError):
            manager.status("t-missing")

        missing = WorkerManager(
            [WorkerSpec(name="missing", description="x", command="definitely-not-real-cmd-xyz")]
        )
        with pytest.raises(RuntimeError):
            await missing.delegate("missing", "task")

        sleeper = WorkerManager(
            [_spec(fake_script, "sleep", "sleep")],
            max_concurrent_tasks=1,
            default_timeout_seconds=30,
        )
        first = await sleeper.delegate("sleep", "task", cwd=str(workdir))
        try:
            with pytest.raises(RuntimeError):
                await sleeper.delegate("sleep", "second", cwd=str(workdir))
            running = await sleeper.wait(str(first["task_id"]), timeout_seconds=0.1)
            assert running["status"] == "running"
        finally:
            await sleeper.cancel(str(first["task_id"]))

    asyncio.run(run())


def test_output_is_truncated_to_tail(fake_script, workdir):
    async def run():
        manager = WorkerManager([_spec(fake_script, "fake", "echo")], max_output_chars=10)
        prompt = "0123456789ABCDEFGHIJ"
        record = await manager.delegate("fake", prompt, cwd=str(workdir))
        result = await manager.wait(str(record["task_id"]), timeout_seconds=10)
        full_output = f"echo:{prompt}\n"
        assert result["output"] == full_output[-10:]
        assert result["output"] != full_output[:10]

    asyncio.run(run())


def test_build_argv_substitutes_prompt_and_wraps_cmd(workdir):
    spec = WorkerSpec(
        name="x",
        description="x",
        command="nonexistent-tool-xyz",
        args=("--prompt", "{prompt}"),
    )
    argv = build_argv(spec, "do it")
    assert argv == ["nonexistent-tool-xyz", "--prompt", "do it"]

    stdin_spec = WorkerSpec(
        name="y", description="y", command="tool", args=("-p", "{prompt}"), prompt_via_stdin=True
    )
    assert build_argv(stdin_spec, "ignored")[1:] == ["-p", "{prompt}"]

    if os.name == "nt":
        cmd_path = workdir / "fake.cmd"
        cmd_path.write_text("@echo off\n", encoding="utf-8")
        cmd_spec = WorkerSpec(name="z", description="z", command=str(cmd_path), args=("-p",))
        assert build_argv(cmd_spec, "x") == ["cmd.exe", "/c", str(cmd_path), "-p"]


def test_rejects_invalid_utf8_prompt(fake_script):
    async def run():
        manager = WorkerManager([_spec(fake_script, "fake", "echo")])
        with pytest.raises(ValueError):
            await manager.delegate("fake", "\ud800")

    asyncio.run(run())


def test_worker_does_not_inherit_backend_secrets(fake_script, workdir, monkeypatch):
    monkeypatch.setenv("LITTLEQ_AUTH_TOKEN", "backend-secret")
    monkeypatch.setenv("GITHUB_TOKEN", "github-secret")

    async def run():
        manager = WorkerManager([_spec(fake_script, "env", "env")])
        record = await manager.delegate("env", "task", cwd=str(workdir))
        result = await manager.wait(str(record["task_id"]), timeout_seconds=10)
        assert result["status"] == "succeeded"
        assert "LITTLEQ=no" in result["output"]
        assert "GITHUB=no" in result["output"]

    asyncio.run(run())


def test_should_match_sensitive_env_keys_case_insensitively():
    for key in (
        "LITTLEQ_AUTH_TOKEN",
        "littleq_auth_token",
        "GITHUB_TOKEN",
        "github_token",
        "Gh_Token",
    ):
        assert is_sensitive_env_key(key) is True
    assert is_sensitive_env_key("PATH") is False


def test_task_session_ownership_and_cancel_session(fake_script, workdir):
    async def run():
        manager = WorkerManager(
            [
                _spec(fake_script, "echo", "echo"),
                _spec(fake_script, "sleep", "sleep"),
            ],
            default_timeout_seconds=30,
        )
        done = await manager.delegate("echo", "hello", cwd=str(workdir), session_id="s-1")
        result = await manager.wait(str(done["task_id"]), timeout_seconds=10, session_id="s-1")
        assert result["status"] == "succeeded"
        with pytest.raises(KeyError):
            manager.status(str(done["task_id"]), session_id="s-2")
        with pytest.raises(KeyError):
            await manager.wait(str(done["task_id"]), session_id="s-2")
        with pytest.raises(KeyError):
            await manager.cancel(str(done["task_id"]), session_id="s-2")

        cancelled = await manager.cancel(str(done["task_id"]), session_id="s-1")
        assert cancelled["status"] == "succeeded"

        running = await manager.delegate("sleep", "wait", cwd=str(workdir), session_id="s-1")
        other = await manager.delegate("sleep", "wait", cwd=str(workdir), session_id="s-2")
        try:
            await manager.cancel_session("s-1")
            assert (
                manager.status(str(running["task_id"]), session_id="s-1")["status"] == "cancelled"
            )
            assert manager.status(str(other["task_id"]), session_id="s-2")["status"] == "running"
        finally:
            await manager.cancel_all()
        assert manager.active_count() == 0

    asyncio.run(run())


def test_claude_worker_spec_uses_safe_headless_defaults():
    spec = claude_worker_spec("C:/fake/claude.cmd")
    assert spec is not None
    assert spec.name == "claude"
    assert spec.prompt_via_stdin is True
    assert spec.args == (
        "-p",
        "--output-format",
        "text",
        "--permission-mode",
        "acceptEdits",
        "--permission-prompts",
        "none",
        "--no-session-persistence",
        "--max-budget-usd",
        "5",
    )
    assert "{prompt}" not in spec.args

    custom = claude_worker_spec(
        "C:/fake/claude.cmd",
        permission_mode="bypassPermissions",
        max_budget_usd=0,
    )
    assert custom is not None
    assert "bypassPermissions" in custom.args
    assert "--max-budget-usd" not in custom.args
