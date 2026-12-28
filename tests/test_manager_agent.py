import asyncio
import json
import sys
import time
from pathlib import Path

import psutil
import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel

from littleq.agent.factory import create_agent
from littleq.agent.manager import ManagerAgent, _summarize_tool_result
from littleq.config import Settings
from littleq.protocol import Token, ToolCall, ToolResult
from littleq.server.app import create_app
from littleq.workers.manager import WorkerManager
from littleq.workers.spec import WorkerSpec


def _tool_returns(messages) -> list:
    returns = []
    for message in messages:
        for part in getattr(message, "parts", []):
            if getattr(part, "part_kind", "") == "tool-return":
                returns.append(part)
    return returns


def _content_dict(content) -> dict:
    if isinstance(content, dict):
        return content
    if isinstance(content, str):
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def _manager_flow_model(worker: str, cwd: str, calls: list | None = None) -> FunctionModel:
    async def stream_function(messages, info: AgentInfo):
        if calls is not None:
            calls.append(len(messages))
        returns = _tool_returns(messages)
        if len(returns) == 0:
            yield {
                0: DeltaToolCall(
                    "delegate_task",
                    json.dumps({"worker": worker, "task": "say hi", "cwd": cwd}),
                    tool_call_id="call-delegate",
                )
            }
        elif len(returns) == 1:
            data = _content_dict(returns[-1].content)
            if not data.get("ok"):
                yield "用户拒绝了"
                return
            task_id = data["task_id"]
            yield {
                0: DeltaToolCall(
                    "wait_task",
                    json.dumps({"task_id": task_id, "timeout_seconds": 10}),
                    tool_call_id="call-wait",
                )
            }
        else:
            data = _content_dict(returns[-1].content)
            assert data["ok"] is True
            yield "任务完成："
            yield "hello"

    return FunctionModel(stream_function=stream_function)


def _text_model(chunks: list[str]) -> FunctionModel:
    async def stream_function(messages, info: AgentInfo):
        for chunk in chunks:
            yield chunk

    return FunctionModel(stream_function=stream_function)


def _fake_worker(workdir: Path, marker: Path | None = None) -> WorkerSpec:
    script = workdir / "worker.py"
    script.write_text(
        "import sys\n"
        "from pathlib import Path\n"
        "marker = Path(sys.argv[1])\n"
        "marker.write_text('ran', encoding='utf-8')\n"
        "print('worker-ok', flush=True)\n",
        encoding="utf-8",
    )
    return WorkerSpec(
        name="fake",
        description="fake worker",
        command=sys.executable,
        args=(str(script), str(marker or workdir / "ran.marker")),
    )


def test_manager_agent_tool_flow_streams_events_and_confirms(workdir):
    marker = workdir / "ran.marker"
    worker = _fake_worker(workdir, marker)
    manager = WorkerManager([worker], default_timeout_seconds=10)
    agent = ManagerAgent(_manager_flow_model("fake", str(workdir)), manager)
    confirm_calls: list[tuple] = []

    async def approve(call_id, tool, description, arguments):
        confirm_calls.append((call_id, tool, description, arguments))
        return True

    async def run():
        return [event async for event in agent.chat("s-1", "帮我完成任务", approve)]

    events = asyncio.run(run())
    assert marker.exists()
    assert len(confirm_calls) == 1
    assert confirm_calls[0][0] == "call-delegate"
    assert confirm_calls[0][1] == "delegate_task"
    assert confirm_calls[0][3]["worker"] == "fake"

    tool_calls = [event for event in events if isinstance(event, ToolCall)]
    assert [(call.name, call.permission.value) for call in tool_calls] == [
        ("delegate_task", "confirm"),
        ("wait_task", "safe"),
    ]
    assert tool_calls[0].call_id == "call-delegate"
    results = [event for event in events if isinstance(event, ToolResult)]
    assert [result.ok for result in results] == [True, True]
    assert results[1].output["output"].strip() == "worker-ok"

    tokens = "".join(event.text for event in events if isinstance(event, Token))
    assert tokens == "任务完成：hello"
    assert events[0].type == "state" and events[0].state.value == "thinking"
    assert events[-2].type == "state" and events[-2].state.value == "idle"
    assert events[-1].type == "done"
    assert all(event.session_id == "s-1" for event in events)


def test_manager_agent_denied_confirmation_does_not_spawn_worker(workdir):
    marker = workdir / "ran.marker"
    manager = WorkerManager([_fake_worker(workdir, marker)], default_timeout_seconds=10)
    agent = ManagerAgent(_manager_flow_model("fake", str(workdir)), manager)

    async def deny(call_id, tool, description, arguments):
        return False

    async def run():
        events = []
        async for event in agent.chat("s-1", "帮我完成任务", deny):
            events.append(event)
            if isinstance(event, ToolResult) and event.call_id == "call-delegate":
                break
        return events

    events = asyncio.run(run())
    result = next(event for event in events if isinstance(event, ToolResult))
    assert result.ok is False
    assert "拒绝" in result.summary
    assert not marker.exists()


def test_manager_agent_without_confirm_channel_refuses_to_spawn(workdir):
    marker = workdir / "ran.marker"
    manager = WorkerManager([_fake_worker(workdir, marker)], default_timeout_seconds=10)
    agent = ManagerAgent(_manager_flow_model("fake", str(workdir)), manager)

    async def run():
        events = []
        async for event in agent.chat("s-1", "帮我完成任务", None):
            events.append(event)
            if isinstance(event, ToolResult) and event.call_id == "call-delegate":
                break
        return events

    events = asyncio.run(run())
    result = next(event for event in events if isinstance(event, ToolResult))
    assert result.ok is False
    assert not marker.exists()


def test_manager_agent_streams_plain_text_and_keeps_history(workdir):
    seen_message_counts: list[int] = []

    async def stream_function(messages, info: AgentInfo):
        seen_message_counts.append(len(messages))
        yield "你好，"
        yield "我是小Q"

    manager = WorkerManager([])
    agent = ManagerAgent(FunctionModel(stream_function=stream_function), manager)

    async def run_once():
        return [event async for event in agent.chat("s-1", "hi", None)]

    first = asyncio.run(run_once())
    second = asyncio.run(run_once())
    tokens = "".join(event.text for event in first if isinstance(event, Token))
    assert tokens == "你好，我是小Q"
    assert seen_message_counts[1] > seen_message_counts[0]
    assert second[-1].type == "done"


def test_factory_always_creates_manager_agent(settings):
    manager_settings = Settings(
        _env_file=None,
        ai_api_key="sk-test",
        data_dir=settings.data_dir,
        agent_max_requests=77,
    )
    agent = create_agent(manager_settings)
    assert isinstance(agent, ManagerAgent)
    assert agent._max_requests == 77
    assert agent._memory_store is not None
    assert agent._memory_store.db_path == manager_settings.memory_db_path

    with pytest.raises(ValueError, match="LITTLEQ_AI_API_KEY"):
        create_agent(Settings(_env_file=None, data_dir=settings.data_dir))

    with pytest.raises(ValueError, match="LITTLEQ_AI_API_KEY"):
        create_agent(
            Settings(
                _env_file=None,
                ai_api_key="your-api-key",
                data_dir=settings.data_dir,
            )
        )

    with pytest.raises(ValueError, match="LITTLEQ_AI_API_KEY"):
        create_app(Settings(_env_file=None, data_dir=settings.data_dir))


def test_manager_agent_list_workers_and_error_tool_results(workdir):
    async def stream_function(messages, info: AgentInfo):
        returns = _tool_returns(messages)
        if len(returns) == 0:
            yield {0: DeltaToolCall("list_workers", "{}", tool_call_id="call-list")}
        elif len(returns) == 1:
            content = returns[-1].content
            if isinstance(content, str):
                content = json.loads(content)
            assert [item["name"] for item in content] == ["fake"]
            yield {
                0: DeltaToolCall(
                    "task_status", json.dumps({"task_id": "t-missing"}), tool_call_id="call-status"
                )
            }
        else:
            yield "已完成查询"

    manager = WorkerManager([_fake_worker(workdir)])
    agent = ManagerAgent(FunctionModel(stream_function=stream_function), manager)

    async def run():
        return [event async for event in agent.chat("s-1", "看看有哪些 worker", None)]

    events = asyncio.run(run())
    calls = [event for event in events if isinstance(event, ToolCall)]
    assert [(call.name, call.permission.value) for call in calls] == [
        ("list_workers", "safe"),
        ("task_status", "safe"),
    ]
    results = [event for event in events if isinstance(event, ToolResult)]
    assert results[0].ok is True
    assert results[1].ok is False
    assert "t-missing" in results[1].summary


def test_ws_manager_cancel_while_waiting_confirmation(workdir, settings):
    marker = workdir / "ran.marker"
    manager = WorkerManager([_fake_worker(workdir, marker)], default_timeout_seconds=10)
    agent = ManagerAgent(_manager_flow_model("fake", str(workdir)), manager)
    client = TestClient(create_app(settings, agent=agent))

    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "帮我完成任务"})
        while True:
            event = websocket.receive_json()
            if event["type"] == "confirm_request":
                break
        websocket.send_json({"type": "cancel", "session_id": "s-1"})
        while True:
            event = websocket.receive_json()
            if event["type"] == "error":
                break
        assert event["code"] == "cancelled"
        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}
    assert not marker.exists()


def test_summarize_tool_result_marks_failures():
    ok, summary, _ = _summarize_tool_result(
        [{"type": "missing", "loc": ("task",), "msg": "Field required"}],
        outcome="retried",
    )
    assert ok is False
    assert "task" in summary
    ok, summary, _ = _summarize_tool_result("Unknown tool: nope", outcome="failed")
    assert ok is False
    assert "Unknown tool" in summary
    ok, summary, _ = _summarize_tool_result({"ok": False, "summary": "用户拒绝"}, outcome="success")
    assert ok is False
    assert summary == "用户拒绝"


def test_manager_agent_tool_validation_and_unknown_tool_report_failure(workdir):
    async def validation_model(messages, info: AgentInfo):
        returns = _tool_returns(messages)
        if not returns:
            yield {
                0: DeltaToolCall(
                    "delegate_task",
                    json.dumps({"worker": "fake"}),
                    tool_call_id="call-invalid",
                )
            }
        else:
            assert returns[-1].outcome == "retried"
            yield "参数有误"

    async def unknown_tool_model(messages, info: AgentInfo):
        returns = _tool_returns(messages)
        if not returns:
            yield {0: DeltaToolCall("no_such_tool", "{}", tool_call_id="call-unknown")}
        else:
            assert returns[-1].outcome != "success"
            yield "工具不存在"

    async def collect(model):
        agent = ManagerAgent(FunctionModel(stream_function=model), WorkerManager([]))
        return [event async for event in agent.chat("s-1", "测试", None)]

    for model in (validation_model, unknown_tool_model):
        events = asyncio.run(collect(model))
        results = [event for event in events if isinstance(event, ToolResult)]
        assert results, events
        assert results[0].ok is False
        assert results[0].summary
        assert any(event.type == "token" for event in events)


def _sleeping_worker(workdir: Path, pid_file: Path) -> WorkerSpec:
    script = workdir / "sleep_worker.py"
    script.write_text(
        "import os\n"
        "import sys\n"
        "import time\n"
        "from pathlib import Path\n"
        "Path(sys.argv[1]).write_text(str(os.getpid()), encoding='utf-8')\n"
        "print('started', flush=True)\n"
        "time.sleep(60)\n",
        encoding="utf-8",
    )
    return WorkerSpec(
        name="fake",
        description="sleeping fake worker",
        command=sys.executable,
        args=(str(script), str(pid_file)),
    )


def _wait_for_pid(pid_file: Path) -> int:
    for _ in range(100):
        if pid_file.exists() and pid_file.read_text(encoding="utf-8").strip():
            return int(pid_file.read_text(encoding="utf-8").strip())
        time.sleep(0.05)
    raise AssertionError("worker pid file was not created")


def _wait_pid_dead(pid: int) -> bool:
    for _ in range(100):
        if not psutil.pid_exists(pid):
            return True
        time.sleep(0.05)
    return False


def _drive_to_waiting_worker(websocket, pid_file: Path) -> int:
    websocket.send_json({"type": "chat", "session_id": "s-1", "text": "帮我执行一个长任务"})
    while True:
        event = websocket.receive_json()
        if event["type"] == "confirm_request":
            websocket.send_json(
                {
                    "type": "confirm_response",
                    "session_id": "s-1",
                    "call_id": event["call_id"],
                    "approved": True,
                }
            )
        if event["type"] == "tool_call" and event["name"] == "wait_task":
            break
    return _wait_for_pid(pid_file)


def test_ws_cancel_running_worker_terminates_process(workdir, settings):
    pid_file = workdir / "worker.pid"
    manager = WorkerManager([_sleeping_worker(workdir, pid_file)], default_timeout_seconds=30)
    agent = ManagerAgent(_manager_flow_model("fake", str(workdir)), manager)
    client = TestClient(create_app(settings, agent=agent))

    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        pid = _drive_to_waiting_worker(websocket, pid_file)
        assert psutil.pid_exists(pid)

        websocket.send_json({"type": "cancel", "session_id": "s-1"})
        while True:
            event = websocket.receive_json()
            if event["type"] == "error":
                break
        assert event["code"] == "cancelled"
        assert _wait_pid_dead(pid)
        assert manager.active_count() == 0
        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def _background_flow_model(worker: str, cwd: str) -> FunctionModel:
    async def stream_function(messages, info: AgentInfo):
        returns = _tool_returns(messages)
        if len(returns) == 0:
            yield {
                0: DeltaToolCall(
                    "delegate_task",
                    json.dumps({"worker": worker, "task": "sleep", "cwd": cwd}),
                    tool_call_id="call-delegate",
                )
            }
        elif len(returns) == 1:
            data = _content_dict(returns[-1].content)
            assert data["ok"] is True
            yield {
                0: DeltaToolCall(
                    "wait_task",
                    json.dumps({"task_id": data["task_id"], "timeout_seconds": 0.2}),
                    tool_call_id="call-wait",
                )
            }
        else:
            yield "任务仍在后台运行"

    return FunctionModel(stream_function=stream_function)


def test_ws_cancel_after_turn_finished_terminates_background_worker(workdir, settings):
    pid_file = workdir / "worker.pid"
    manager = WorkerManager([_sleeping_worker(workdir, pid_file)], default_timeout_seconds=30)
    agent = ManagerAgent(_background_flow_model("fake", str(workdir)), manager)
    client = TestClient(create_app(settings, agent=agent))

    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "后台执行"})
        while True:
            event = websocket.receive_json()
            if event["type"] == "confirm_request":
                websocket.send_json(
                    {
                        "type": "confirm_response",
                        "session_id": "s-1",
                        "call_id": event["call_id"],
                        "approved": True,
                    }
                )
            if event["type"] == "done":
                break
        pid = _wait_for_pid(pid_file)
        assert psutil.pid_exists(pid)
        assert manager.active_count() == 1

        websocket.send_json({"type": "cancel", "session_id": "s-1"})
        assert websocket.receive_json() == {
            "type": "state",
            "session_id": "s-1",
            "state": "idle",
        }
        assert _wait_pid_dead(pid)
        assert manager.active_count() == 0
        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_manager_agent_generator_close_cancels_worker(workdir):
    pid_file = workdir / "worker.pid"
    manager = WorkerManager([_sleeping_worker(workdir, pid_file)], default_timeout_seconds=30)
    agent = ManagerAgent(_manager_flow_model("fake", str(workdir)), manager)

    async def approve(call_id, tool, description, arguments):
        return True

    async def run():
        gen = agent.chat("s-1", "任务", approve)
        async for event in gen:
            if isinstance(event, ToolResult) and event.call_id == "call-delegate":
                break
        pid = _wait_for_pid(pid_file)
        assert psutil.pid_exists(pid)
        await gen.aclose()
        for _ in range(100):
            if not psutil.pid_exists(pid):
                break
            await asyncio.sleep(0.05)
        assert not psutil.pid_exists(pid)
        assert manager.active_count() == 0

    asyncio.run(run())


def test_manager_agent_error_after_delegate_cancels_worker(workdir):
    pid_file = workdir / "worker.pid"
    manager = WorkerManager([_sleeping_worker(workdir, pid_file)], default_timeout_seconds=30)

    async def failing_model(messages, info: AgentInfo):
        returns = _tool_returns(messages)
        if len(returns) == 0:
            yield {
                0: DeltaToolCall(
                    "delegate_task",
                    json.dumps({"worker": "fake", "task": "sleep", "cwd": str(workdir)}),
                    tool_call_id="call-delegate",
                )
            }
        else:
            await asyncio.sleep(0.4)
            raise RuntimeError("model exploded")

    agent = ManagerAgent(FunctionModel(stream_function=failing_model), manager)

    async def approve(call_id, tool, description, arguments):
        return True

    async def run():
        events = [event async for event in agent.chat("s-1", "任务", approve)]
        assert events[-2].type == "state" and events[-2].state.value == "idle"
        assert events[-1].type == "error"
        assert events[-1].code == "internal_error"
        pid = _wait_for_pid(pid_file)
        for _ in range(100):
            if not psutil.pid_exists(pid):
                break
            await asyncio.sleep(0.05)
        assert not psutil.pid_exists(pid)
        assert manager.active_count() == 0

    asyncio.run(run())


def test_ws_disconnect_cancels_running_worker(workdir, settings):
    pid_file = workdir / "worker.pid"
    manager = WorkerManager([_sleeping_worker(workdir, pid_file)], default_timeout_seconds=30)
    agent = ManagerAgent(_manager_flow_model("fake", str(workdir)), manager)
    client = TestClient(create_app(settings, agent=agent))

    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        pid = _drive_to_waiting_worker(websocket, pid_file)
        assert psutil.pid_exists(pid)

    assert _wait_pid_dead(pid)
    assert manager.active_count() == 0


def test_ws_manager_agent_end_to_end_confirmation(workdir, settings):
    worker = _fake_worker(workdir)
    manager = WorkerManager([worker], default_timeout_seconds=10)
    agent = ManagerAgent(_manager_flow_model("fake", str(workdir)), manager)
    client = TestClient(create_app(settings, agent=agent))

    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "帮我完成任务"})
        events = []
        while True:
            event = websocket.receive_json()
            events.append(event)
            if event["type"] == "confirm_request":
                assert event["session_id"] == "s-1"
                assert event["call_id"] == "call-delegate"
                assert event["tool"] == "delegate_task"
                websocket.send_json(
                    {
                        "type": "confirm_response",
                        "session_id": "s-1",
                        "call_id": "call-delegate",
                        "approved": True,
                    }
                )
            if event["type"] == "done":
                break

    types = [event["type"] for event in events]
    assert types[0] == "state"
    assert "tool_call" in types and "confirm_request" in types and "tool_result" in types
    delegate_index = next(
        index
        for index, event in enumerate(events)
        if event["type"] == "tool_call" and event["name"] == "delegate_task"
    )
    confirm_index = types.index("confirm_request")
    assert delegate_index < confirm_index
    assert events[delegate_index]["permission"] == "confirm"
    assert (
        "".join(event["text"] for event in events if event["type"] == "token") == "任务完成：hello"
    )
    assert types[-2:] == ["state", "done"]
