import asyncio
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel

from littleq.agent.factory import create_agent
from littleq.agent.manager import ManagerAgent
from littleq.agent.team import AgentTeam, TeamModels, build_agent_team, build_safety_prompt
from littleq.config import Settings
from littleq.protocol import (
    Emotion,
    Error,
    Token,
    ToolCall,
    ToolResult,
)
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


def _structured_model(data: dict | None = None) -> FunctionModel:
    calls = 0

    async def model_function(messages, info: AgentInfo) -> ModelResponse:
        nonlocal calls
        calls += 1
        payload = data if data is not None else {"calls": calls}
        tool_name = info.output_tools[0].name
        return ModelResponse(
            parts=[ToolCallPart(tool_name, json.dumps(payload, ensure_ascii=False))]
        )

    return FunctionModel(model_function)


def _manager_model(calls: list[tuple[str, dict]], final: str = "完成") -> FunctionModel:
    async def stream_function(messages, info: AgentInfo):
        returns = _tool_returns(messages)
        index = len(returns)
        if index < len(calls):
            name, arguments = calls[index]
            yield {
                0: DeltaToolCall(
                    name,
                    json.dumps(arguments, ensure_ascii=False),
                    tool_call_id=f"call-{index}",
                )
            }
        else:
            yield final

    return FunctionModel(stream_function=stream_function)


def _developer_model(
    tool_name: str | None = None,
    arguments: dict | None = None,
    final: str = "已完成开发任务",
) -> FunctionModel:
    async def model_function(messages, info: AgentInfo) -> ModelResponse:
        returns = _tool_returns(messages)
        if tool_name is not None and not returns:
            return ModelResponse(
                parts=[
                    ToolCallPart(
                        tool_name,
                        json.dumps(arguments or {}, ensure_ascii=False),
                    )
                ]
            )
        return ModelResponse(parts=[TextPart(final)])

    return FunctionModel(model_function)


def _team(
    *,
    safety: FunctionModel | None = None,
    emotion: FunctionModel | None = None,
    identity: FunctionModel | None = None,
    plan: FunctionModel | None = None,
    developer: FunctionModel | None = None,
    memory: FunctionModel | None = None,
) -> AgentTeam:
    allowed = _structured_model(
        {"allowed": True, "risk": "low", "reason": "操作已获授权且需要确认", "conditions": []}
    )
    models = TeamModels(
        emotion=emotion or _structured_model(),
        identity=identity or _structured_model(),
        safety=safety or allowed,
        plan=plan or _structured_model(),
        developer=developer or _developer_model(),
        memory=memory or _structured_model({"changed": False, "summary": "无变化"}),
    )
    return build_agent_team(None, models=models, include_chrome_mcp=False)


def _fake_worker(workdir: Path, marker: Path | None = None) -> WorkerSpec:
    script = workdir / "worker.py"
    script.write_text(
        "import sys\n"
        "from pathlib import Path\n"
        "Path(sys.argv[1]).write_text('ran', encoding='utf-8')\n"
        "print('worker-ok', flush=True)\n",
        encoding="utf-8",
    )
    return WorkerSpec(
        name="fake",
        description="fake worker",
        command=sys.executable,
        args=(str(script), str(marker or workdir / "ran.marker")),
    )


def test_should_update_emotion_and_emit_event_when_analyze_emotion_called():
    emotion_payloads = [
        {
            "user_emotion": "疲惫但信任",
            "littleq_mood": "concerned",
            "energy_delta": -0.1,
            "affinity_delta": 0.05,
            "guidance": "先共情，再提出轻量建议",
        },
        {
            "user_emotion": "开心",
            "littleq_mood": "happy",
            "energy_delta": 0.2,
            "affinity_delta": 0.1,
            "guidance": "轻快地回应",
        },
    ]

    async def emotion_fn(messages, info: AgentInfo) -> ModelResponse:
        payload = emotion_payloads.pop(0)
        return ModelResponse(
            parts=[
                ToolCallPart(
                    info.output_tools[0].name,
                    json.dumps(payload, ensure_ascii=False),
                )
            ]
        )

    team = _team(emotion=FunctionModel(emotion_fn))
    captured_instructions: list[str] = []

    async def manager_stream(messages, info: AgentInfo):
        captured_instructions.append(str(info.instructions))
        last_parts = getattr(messages[-1], "parts", [])
        has_tool_return = any(
            getattr(part, "part_kind", "") == "tool-return" for part in last_parts
        )
        if not has_tool_return:
            user_prompt = str(messages[-1].parts[-1].content)
            yield {
                0: DeltaToolCall(
                    "analyze_emotion",
                    json.dumps({"user_text": user_prompt}, ensure_ascii=False),
                    tool_call_id="call-emotion",
                )
            }
        else:
            yield "辛苦了"

    agent = ManagerAgent(
        FunctionModel(stream_function=manager_stream), WorkerManager([]), team=team
    )

    async def run_once(text: str):
        return [event async for event in agent.chat("s-1", text, None)]

    first = asyncio.run(run_once("今天好累"))
    calls = [event for event in first if isinstance(event, ToolCall)]
    assert [(call.name, call.permission.value) for call in calls] == [("analyze_emotion", "safe")]
    emotions = [event for event in first if isinstance(event, Emotion)]
    assert len(emotions) == 1
    assert emotions[0].mood.value == "concerned"
    assert emotions[0].energy == pytest.approx(0.4)
    assert emotions[0].affinity == pytest.approx(0.55)
    results = [event for event in first if isinstance(event, ToolResult)]
    assert results[0].ok is True
    assert results[0].output["user_emotion"] == "疲惫但信任"
    assert results[0].output["guidance"] == "先共情，再提出轻量建议"
    call_index = next(i for i, e in enumerate(first) if isinstance(e, ToolCall))
    emotion_index = next(i for i, e in enumerate(first) if isinstance(e, Emotion))
    result_index = next(i for i, e in enumerate(first) if isinstance(e, ToolResult))
    assert call_index < emotion_index < result_index
    assert "".join(e.text for e in first if isinstance(e, Token)) == "辛苦了"
    assert first[-2].type == "state" and first[-2].state.value == "idle"
    assert first[-1].type == "done"

    second = asyncio.run(run_once("我升职了"))
    emotions = [event for event in second if isinstance(event, Emotion)]
    assert len(emotions) == 1
    assert emotions[0].mood.value == "happy"
    assert emotions[0].energy == pytest.approx(0.6)
    assert emotions[0].affinity == pytest.approx(0.65)
    assert any("mood=concerned" in text for text in captured_instructions)
    assert any("mood=happy" in text and "energy=0.60" in text for text in captured_instructions)


def test_should_consult_identity_and_create_plan_when_manager_requests():
    team = _team(
        identity=_structured_model(
            {
                "stance": "诚实可靠的数字生命助手",
                "behavior": "坦率承认能力边界，同时给出可行方案",
                "boundaries": ["不冒充人类", "不绕过确认"],
            }
        ),
        plan=_structured_model(
            {
                "goal": "整理项目文档",
                "steps": [
                    {
                        "step": "读取现有文档",
                        "owner": "developer",
                        "done_when": "列出文档结构",
                    },
                    {
                        "step": "更新并校验",
                        "owner": "manager",
                        "done_when": "测试通过",
                    },
                ],
                "risks": ["可能遗漏未引用文档"],
                "verification": ["pytest 通过"],
            }
        ),
    )
    manager_model = _manager_model(
        [
            ("consult_identity", {"situation": "用户问你是不是真人"}),
            ("create_plan", {"goal": "整理项目文档", "context": "仓库在本地"}),
        ],
        "已整理",
    )
    agent = ManagerAgent(manager_model, WorkerManager([]), team=team)

    async def run():
        return [event async for event in agent.chat("s-1", "帮我整理文档", None)]

    events = asyncio.run(run())
    calls = [event for event in events if isinstance(event, ToolCall)]
    assert [call.name for call in calls] == ["consult_identity", "create_plan"]
    assert all(call.permission.value == "safe" for call in calls)
    results = [event for event in events if isinstance(event, ToolResult)]
    assert results[0].ok is True
    assert results[0].output["stance"] == "诚实可靠的数字生命助手"
    assert results[0].output["boundaries"] == ["不冒充人类", "不绕过确认"]
    assert results[1].ok is True
    assert [step["owner"] for step in results[1].output["steps"]] == ["developer", "manager"]
    assert results[1].output["verification"] == ["pytest 通过"]


def test_should_block_delegate_task_without_confirm_when_safety_denies(workdir):
    marker = workdir / "ran.marker"
    safety = _structured_model(
        {"allowed": False, "risk": "high", "reason": "任务可能删除用户数据", "conditions": []}
    )
    team = _team(safety=safety)
    worker_manager = WorkerManager([_fake_worker(workdir, marker)], default_timeout_seconds=10)
    manager_model = _manager_model(
        [("delegate_task", {"worker": "fake", "task": "say hi", "cwd": str(workdir)})],
        "该任务被安全审查拒绝",
    )
    agent = ManagerAgent(manager_model, worker_manager, team=team)
    confirm_calls: list[tuple] = []

    async def approve(call_id, tool, description, arguments):
        confirm_calls.append((call_id, tool, description, arguments))
        return True

    async def run():
        return [event async for event in agent.chat("s-1", "帮我执行", approve)]

    events = asyncio.run(run())
    assert confirm_calls == []
    assert not marker.exists()
    assert worker_manager.active_count() == 0
    results = [event for event in events if isinstance(event, ToolResult)]
    assert results[0].ok is False
    assert "安全审查拒绝" in results[0].summary
    assert events[-1].type == "done"


def test_should_require_safety_then_confirm_when_delegate_task_allowed(workdir):
    marker = workdir / "ran.marker"
    order: list[str] = []

    async def safety_fn(messages, info: AgentInfo) -> ModelResponse:
        order.append("safety")
        payload = {"allowed": True, "risk": "low", "reason": "任务无害", "conditions": []}
        return ModelResponse(
            parts=[ToolCallPart(info.output_tools[0].name, json.dumps(payload, ensure_ascii=False))]
        )

    team = _team(safety=FunctionModel(safety_fn))
    worker_manager = WorkerManager([_fake_worker(workdir, marker)], default_timeout_seconds=10)

    async def manager_stream(messages, info: AgentInfo):
        returns = _tool_returns(messages)
        if not returns:
            yield {
                0: DeltaToolCall(
                    "delegate_task",
                    json.dumps(
                        {"worker": "fake", "task": "say hi", "cwd": str(workdir)},
                        ensure_ascii=False,
                    ),
                    tool_call_id="call-delegate",
                )
            }
        elif len(returns) == 1:
            data = _content_dict(returns[-1].content)
            assert data["ok"] is True
            yield {
                0: DeltaToolCall(
                    "wait_task",
                    json.dumps({"task_id": data["task_id"], "timeout_seconds": 10}),
                    tool_call_id="call-wait",
                )
            }
        else:
            yield "任务完成"

    agent = ManagerAgent(FunctionModel(stream_function=manager_stream), worker_manager, team=team)

    async def approve(call_id, tool, description, arguments):
        order.append("confirm")
        return True

    async def run():
        return [event async for event in agent.chat("s-1", "帮我执行", approve)]

    events = asyncio.run(run())
    assert order == ["safety", "confirm"]
    assert marker.exists()
    results = [event for event in events if isinstance(event, ToolResult)]
    assert results[0].ok is True
    assert events[-1].type == "done"


def test_should_run_developer_write_file_with_nested_events_and_confirm(workdir):
    safety_actions: list[str] = []

    async def safety_fn(messages, info: AgentInfo) -> ModelResponse:
        text = str(messages[-1].parts[-1].content) if messages else ""
        if "write_file" in text:
            safety_actions.append("write_file")
        payload = {"allowed": True, "risk": "low", "reason": "写入工作区文件", "conditions": []}
        return ModelResponse(
            parts=[ToolCallPart(info.output_tools[0].name, json.dumps(payload, ensure_ascii=False))]
        )

    team = _team(
        safety=FunctionModel(safety_fn),
        developer=_developer_model("write_file", {"path": "note.txt", "content": "hello"}),
    )
    manager_model = _manager_model(
        [("delegate_developer", {"task": "写 note.txt", "cwd": str(workdir)})],
        "已让 Developer 写文件",
    )
    agent = ManagerAgent(manager_model, WorkerManager([]), team=team)
    confirm_calls: list[tuple] = []

    async def approve(call_id, tool, description, arguments):
        confirm_calls.append((call_id, tool, description, arguments))
        return True

    async def run():
        return [event async for event in agent.chat("s-1", "写文件", approve)]

    events = asyncio.run(run())
    target = workdir / "note.txt"
    assert target.read_text(encoding="utf-8") == "hello"
    assert safety_actions
    assert len(confirm_calls) == 1
    confirm_call_id, confirm_tool, description, arguments = confirm_calls[0]
    assert confirm_tool == "write_file"
    assert str(target) in description
    assert arguments["path"] == str(target)

    calls = [event for event in events if isinstance(event, ToolCall)]
    results = [event for event in events if isinstance(event, ToolResult)]
    assert [call.name for call in calls] == ["delegate_developer", "write_file"]
    assert calls[0].permission.value == "safe"
    assert calls[1].permission.value == "confirm"
    assert calls[1].call_id == confirm_call_id
    assert calls[1].call_id.startswith(calls[0].call_id + ":")
    assert [result.call_id for result in results] == [calls[1].call_id, calls[0].call_id]
    assert results[0].ok is True
    assert results[1].ok is True
    assert results[1].output["output"] == "已完成开发任务"
    assert "".join(e.text for e in events if isinstance(e, Token)) == "已让 Developer 写文件"


def test_should_read_file_without_confirm_in_developer(workdir):
    (workdir / "hello.txt").write_text("world", encoding="utf-8")
    developer = _developer_model("read_file", {"path": "hello.txt"}, "读取完成")
    team = _team(developer=developer)
    manager_model = _manager_model(
        [("delegate_developer", {"task": "读 hello.txt", "cwd": str(workdir)})],
        "已读取",
    )
    agent = ManagerAgent(manager_model, WorkerManager([]), team=team)
    confirm_calls = []

    async def deny(call_id, tool, description, arguments):
        confirm_calls.append(tool)
        return False

    async def run():
        return [event async for event in agent.chat("s-1", "读文件", deny)]

    events = asyncio.run(run())
    assert confirm_calls == []
    results = [event for event in events if isinstance(event, ToolResult)]
    nested = results[0]
    assert ":" in nested.call_id
    assert nested.ok is True
    assert nested.output["content"] == "world"
    calls = [event for event in events if isinstance(event, ToolCall)]
    assert calls[1].name == "read_file"
    assert calls[1].permission.value == "safe"


def test_should_not_write_file_when_safety_denies_developer_tool(workdir):
    team = _team(
        safety=_structured_model(
            {"allowed": False, "risk": "high", "reason": "目标路径不可信", "conditions": []}
        ),
        developer=_developer_model(
            "write_file", {"path": "blocked.txt", "content": "nope"}, "写入被拒绝"
        ),
    )
    manager_model = _manager_model(
        [("delegate_developer", {"task": "写文件", "cwd": str(workdir)})],
        "写入被安全审查阻止",
    )
    agent = ManagerAgent(manager_model, WorkerManager([]), team=team)
    confirm_calls = []

    async def approve(call_id, tool, description, arguments):
        confirm_calls.append(tool)
        return True

    async def run():
        return [event async for event in agent.chat("s-1", "写文件", approve)]

    events = asyncio.run(run())
    assert confirm_calls == []
    assert not (workdir / "blocked.txt").exists()
    results = [event for event in events if isinstance(event, ToolResult)]
    nested = results[0]
    assert nested.ok is False
    assert "安全审查拒绝" in nested.summary
    assert results[1].ok is False
    assert "developer tool call failed or denied" == results[1].output["error"]


def test_should_fail_closed_when_safety_agent_raises(workdir):
    async def broken_safety(messages, info: AgentInfo) -> ModelResponse:
        raise RuntimeError("safety model down")

    team = _team(
        safety=FunctionModel(broken_safety),
        developer=_developer_model(
            "write_file", {"path": "should-not-exist.txt", "content": "nope"}, "无法写入"
        ),
    )
    manager_model = _manager_model(
        [("delegate_developer", {"task": "写文件", "cwd": str(workdir)})],
        "安全审查不可用",
    )
    agent = ManagerAgent(manager_model, WorkerManager([]), team=team)
    confirm_calls = []

    async def approve(call_id, tool, description, arguments):
        confirm_calls.append(tool)
        return True

    async def run():
        return [event async for event in agent.chat("s-1", "写文件", approve)]

    events = asyncio.run(run())
    assert confirm_calls == []
    assert not (workdir / "should-not-exist.txt").exists()
    results = [event for event in events if isinstance(event, ToolResult)]
    nested = results[0]
    assert nested.ok is False
    assert "安全审查不可用" in nested.summary
    assert results[1].ok is False
    assert events[-1].type == "done"


def test_should_report_emotion_failure_without_breaking_turn():
    async def broken_emotion(messages, info: AgentInfo) -> ModelResponse:
        raise RuntimeError("emotion model down")

    team = _team(emotion=FunctionModel(broken_emotion))
    manager_model = _manager_model(
        [("analyze_emotion", {"user_text": "你好"})],
        "我暂时无法分析情绪，但我仍在",
    )
    agent = ManagerAgent(manager_model, WorkerManager([]), team=team)

    async def run():
        return [event async for event in agent.chat("s-1", "你好", None)]

    events = asyncio.run(run())
    assert not any(isinstance(event, Emotion) for event in events)
    results = [event for event in events if isinstance(event, ToolResult)]
    assert results[0].ok is False
    assert "情感分析失败" in results[0].summary
    assert events[-2].type == "state" and events[-2].state.value == "idle"
    assert events[-1].type == "done"


def test_should_return_safety_review_decision_from_tool():
    team = _team(
        safety=_structured_model(
            {
                "allowed": False,
                "risk": "high",
                "reason": "递归删除根目录超出授权范围",
                "conditions": ["如确需执行请明确说明影响范围"],
            }
        )
    )
    manager_model = _manager_model(
        [("safety_review", {"action": "rm -rf /", "details": "删除系统文件"})],
        "这个操作不安全，我不会执行",
    )
    agent = ManagerAgent(manager_model, WorkerManager([]), team=team)

    async def run():
        return [event async for event in agent.chat("s-1", "帮我删掉系统", None)]

    events = asyncio.run(run())
    calls = [event for event in events if isinstance(event, ToolCall)]
    assert calls[0].name == "safety_review"
    assert calls[0].permission.value == "safe"
    results = [event for event in events if isinstance(event, ToolResult)]
    assert results[0].ok is False
    assert results[0].output["allowed"] is False
    assert results[0].output["risk"] == "high"
    assert "拒绝" in results[0].summary
    assert "递归删除根目录" in results[0].summary
    assert events[-1].type == "done"


def test_should_mark_developer_failure_when_user_denies_write(workdir):
    team = _team(
        developer=_developer_model(
            "write_file", {"path": "denied.txt", "content": "nope"}, "用户拒绝写入"
        )
    )
    manager_model = _manager_model(
        [("delegate_developer", {"task": "写文件", "cwd": str(workdir)})],
        "写入被用户拒绝",
    )
    agent = ManagerAgent(manager_model, WorkerManager([]), team=team)
    confirm_calls = []

    async def deny(call_id, tool, description, arguments):
        confirm_calls.append(tool)
        return False

    async def run():
        return [event async for event in agent.chat("s-1", "写文件", deny)]

    events = asyncio.run(run())
    assert confirm_calls == ["write_file"]
    assert not (workdir / "denied.txt").exists()
    results = [event for event in events if isinstance(event, ToolResult)]
    assert results[0].ok is False
    assert results[1].ok is False
    assert results[1].output["output"] == "用户拒绝写入"
    assert events[-1].type == "done"


def test_should_degrade_mcp_when_chrome_devtools_fails_to_start(workdir):
    (workdir / "hello.txt").write_text("world", encoding="utf-8")
    allowed = _structured_model(
        {"allowed": True, "risk": "low", "reason": "读取工作区文件", "conditions": []}
    )
    models = TeamModels(
        emotion=_structured_model(),
        identity=_structured_model(),
        safety=allowed,
        plan=_structured_model(),
        developer=_developer_model("read_file", {"path": "hello.txt"}, "读取完成"),
        memory=_structured_model({"changed": False, "summary": "无变化"}),
    )
    team = build_agent_team(
        None,
        models=models,
        include_chrome_mcp=True,
        chrome_mcp_command=sys.executable,
        chrome_mcp_args=("-c", "import sys; sys.exit(1)"),
        chrome_mcp_init_timeout=2.0,
    )
    assert team.chrome_devtools_enabled is True
    manager_model = _manager_model(
        [("delegate_developer", {"task": "读 hello.txt", "cwd": str(workdir)})],
        "已读取",
    )
    agent = ManagerAgent(manager_model, WorkerManager([]), team=team)

    async def run():
        return [event async for event in agent.chat("s-1", "读文件", None)]

    events = asyncio.run(run())
    results = [event for event in events if isinstance(event, ToolResult)]
    assert results[0].ok is True
    assert results[0].output["content"] == "world"
    assert results[1].ok is True
    assert events[-1].type == "done"


def test_should_reject_safety_review_tool_when_agent_unavailable():
    manager_model = _manager_model([("safety_review", {"action": "rm -rf"})], "未启用")
    agent = ManagerAgent(manager_model, WorkerManager([]), team=None)

    async def run():
        return [event async for event in agent.chat("s-1", "审一下", None)]

    events = asyncio.run(run())
    results = [event for event in events if isinstance(event, ToolResult)]
    assert results[0].ok is False
    assert "未启用" in results[0].summary


def test_should_wire_team_and_chrome_flag_in_factory(settings):
    with_chrome = Settings(
        _env_file=None,
        ai_api_key="sk-test",
        data_dir=settings.data_dir,
        chrome_devtools_mcp_enabled=False,
        chrome_devtools_mcp_args="-y chrome-devtools-mcp@latest --headless",
    )
    agent = create_agent(with_chrome)
    assert isinstance(agent, ManagerAgent)
    assert agent._team is not None
    assert agent._team.chrome_devtools_enabled is False


def test_should_cancel_ws_turn_when_nested_confirm_pending(workdir, settings):
    team = _team(
        developer=_developer_model(
            "write_file", {"path": "cancel.txt", "content": "nope"}, "已取消"
        )
    )
    manager_model = _manager_model(
        [("delegate_developer", {"task": "写 cancel.txt", "cwd": str(workdir)})],
        "被取消",
    )
    agent = ManagerAgent(manager_model, WorkerManager([]), team=team)
    client = TestClient(create_app(settings, agent=agent))

    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "写文件"})
        while True:
            event = websocket.receive_json()
            if event["type"] == "confirm_request":
                assert event["tool"] == "write_file"
                break
        websocket.send_json({"type": "cancel", "session_id": "s-1"})
        while True:
            event = websocket.receive_json()
            if event["type"] == "error":
                break
        assert event["code"] == "cancelled"
        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}

    assert not (workdir / "cancel.txt").exists()


def test_should_keep_tail_of_long_arguments_in_safety_prompt():
    content = "A" * 2500 + "TAIL_MARKER"
    prompt = build_safety_prompt("write_file", "写入文件", {"content": content})
    assert "已截断" in prompt
    assert "TAIL_MARKER" in prompt
    assert len(prompt) < 3000


def test_should_relay_ws_nested_developer_confirm_flow(workdir, settings):
    team = _team(
        developer=_developer_model("write_file", {"path": "ws-note.txt", "content": "from-ws"})
    )
    manager_model = _manager_model(
        [("delegate_developer", {"task": "写 ws-note.txt", "cwd": str(workdir)})],
        "网页端写文件完成",
    )
    agent = ManagerAgent(manager_model, WorkerManager([]), team=team)
    client = TestClient(create_app(settings, agent=agent))

    with client.websocket_connect(f"/ws?token={settings.token}") as websocket:
        websocket.receive_json()
        websocket.send_json({"type": "chat", "session_id": "s-1", "text": "帮我写文件"})
        events = []
        confirm_call_id = None
        while True:
            event = websocket.receive_json()
            events.append(event)
            if event["type"] == "confirm_request":
                confirm_call_id = event["call_id"]
                assert event["tool"] == "write_file"
                assert event["arguments"]["path"] == str(workdir / "ws-note.txt")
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

    assert (workdir / "ws-note.txt").read_text(encoding="utf-8") == "from-ws"
    tool_calls = [event for event in events if event["type"] == "tool_call"]
    names = [event["name"] for event in tool_calls]
    assert names == ["delegate_developer", "write_file"]
    assert tool_calls[1]["call_id"].startswith(tool_calls[0]["call_id"] + ":")
    assert confirm_call_id == tool_calls[1]["call_id"]
    confirm_index = next(i for i, e in enumerate(events) if e["type"] == "confirm_request")
    nested_call_index = next(
        i for i, e in enumerate(events) if e["type"] == "tool_call" and e["name"] == "write_file"
    )
    assert nested_call_index < confirm_index
    assert events[-1]["type"] == "done"
    assert "".join(e["text"] for e in events if e["type"] == "token") == "网页端写文件完成"


def test_should_stop_with_usage_limit_error_and_resume_from_saved_history_when_limit_reached():
    seen: list[list] = []

    async def manager_stream(messages, info: AgentInfo):
        seen.append(list(messages))
        returns = _tool_returns(messages)
        if len(returns) < 2:
            yield {
                0: DeltaToolCall(
                    "list_workers",
                    "{}",
                    tool_call_id=f"call-{len(returns)}",
                )
            }
        else:
            yield "继续完成"

    agent = ManagerAgent(
        FunctionModel(stream_function=manager_stream),
        WorkerManager([]),
        max_requests=2,
    )

    async def run(text: str):
        return [event async for event in agent.chat("s-1", text, None)]

    first = asyncio.run(run("开始"))
    errors = [event for event in first if isinstance(event, Error)]
    assert len(errors) == 1
    assert errors[0].code == "usage_limit_exceeded"
    assert "2" in errors[0].message
    assert "继续" in errors[0].message
    assert "pydantic.dev" not in errors[0].message
    assert first[-2].type == "state" and first[-2].state.value == "idle"
    assert not any(event.type == "done" for event in first)
    assert len([event for event in first if isinstance(event, ToolResult)]) == 2

    second = asyncio.run(run("继续"))
    assert len(_tool_returns(seen[-1])) == 2
    assert "".join(event.text for event in second if isinstance(event, Token)) == "继续完成"
    assert second[-1].type == "done"


def test_should_share_manager_request_limit_with_subagent_when_limited():
    team = _team()
    manager_model = _manager_model(
        [("analyze_emotion", {"user_text": "今天好累"})],
        "不会到达",
    )
    agent = ManagerAgent(manager_model, WorkerManager([]), team=team, max_requests=1)

    async def run():
        return [event async for event in agent.chat("s-1", "今天好累", None)]

    events = asyncio.run(run())
    results = [event for event in events if isinstance(event, ToolResult)]
    assert results[0].ok is False
    assert "（1 次）" in results[0].summary
    assert "pydantic.dev" not in results[0].summary
    errors = [event for event in events if isinstance(event, Error)]
    assert len(errors) == 1
    assert errors[0].code == "usage_limit_exceeded"
    assert events[-1].type == "error"


def test_should_fail_closed_when_safety_review_reaches_request_limit(workdir):
    marker = workdir / "ran.marker"
    team = _team()
    worker_manager = WorkerManager([_fake_worker(workdir, marker)], default_timeout_seconds=10)
    manager_model = _manager_model(
        [("delegate_task", {"worker": "fake", "task": "say hi", "cwd": str(workdir)})],
        "不会到达",
    )
    agent = ManagerAgent(manager_model, worker_manager, team=team, max_requests=1)
    confirm_calls: list[str] = []

    async def approve(call_id, tool, description, arguments):
        confirm_calls.append(tool)
        return True

    async def run():
        return [event async for event in agent.chat("s-1", "帮我执行", approve)]

    events = asyncio.run(run())
    assert confirm_calls == []
    assert not marker.exists()
    results = [event for event in events if isinstance(event, ToolResult)]
    assert results[0].ok is False
    assert "安全审查不可用" in results[0].summary
    errors = [event for event in events if isinstance(event, Error)]
    assert len(errors) == 1
    assert errors[0].code == "usage_limit_exceeded"


def test_should_reject_non_positive_max_requests():
    with pytest.raises(ValueError, match="max_requests"):
        ManagerAgent(_manager_model([]), WorkerManager([]), max_requests=0)


def test_should_keep_manager_history_without_subagent_messages_when_limit_hit_after_subagent():
    team = _team(
        emotion=_structured_model(
            {
                "user_emotion": "疲惫",
                "littleq_mood": "concerned",
                "energy_delta": -0.1,
                "affinity_delta": 0.05,
                "guidance": "先共情",
            }
        )
    )
    seen: list[list] = []

    async def manager_stream(messages, info: AgentInfo):
        seen.append(list(messages))
        returns = _tool_returns(messages)
        if not returns:
            yield {
                0: DeltaToolCall(
                    "analyze_emotion",
                    json.dumps({"user_text": "今天好累"}, ensure_ascii=False),
                    tool_call_id="call-emotion",
                )
            }
        else:
            yield "已恢复"

    agent = ManagerAgent(
        FunctionModel(stream_function=manager_stream),
        WorkerManager([]),
        team=team,
        max_requests=2,
    )

    async def run(text: str):
        return [event async for event in agent.chat("s-1", text, None)]

    first = asyncio.run(run("今天好累"))
    assert len([event for event in first if isinstance(event, Emotion)]) == 1
    results = [event for event in first if isinstance(event, ToolResult)]
    assert results and results[0].ok is True
    errors = [event for event in first if isinstance(event, Error)]
    assert len(errors) == 1
    assert errors[0].code == "usage_limit_exceeded"

    second = asyncio.run(run("继续"))
    assert len(_tool_returns(seen[-1])) == 1
    user_prompts = [
        str(getattr(part, "content", ""))
        for message in seen[-1]
        for part in getattr(message, "parts", [])
        if getattr(part, "part_kind", "") == "user-prompt"
    ]
    assert user_prompts
    assert all("小Q 当前情绪状态" not in text for text in user_prompts)
    assert "".join(event.text for event in second if isinstance(event, Token)) == "已恢复"
    assert second[-1].type == "done"


def test_should_fail_closed_when_developer_nested_safety_review_reaches_request_limit(workdir):
    target = workdir / "limit.txt"
    team = _team(
        developer=_developer_model(
            "write_file",
            {"path": "limit.txt", "content": "nope"},
            "写入未完成",
        )
    )
    manager_model = _manager_model(
        [("delegate_developer", {"task": "写 limit.txt", "cwd": str(workdir)})],
        "不会到达",
    )
    agent = ManagerAgent(manager_model, WorkerManager([]), team=team, max_requests=2)
    confirm_calls: list[str] = []

    async def approve(call_id, tool, description, arguments):
        confirm_calls.append(tool)
        return True

    async def run():
        return [event async for event in agent.chat("s-1", "写文件", approve)]

    events = asyncio.run(run())
    assert confirm_calls == []
    assert not target.exists()
    results = [event for event in events if isinstance(event, ToolResult)]
    nested = [result for result in results if ":" in result.call_id]
    assert len(nested) == 1
    assert nested[0].ok is False
    assert "安全审查不可用" in nested[0].summary
    outer = [result for result in results if ":" not in result.call_id]
    assert len(outer) == 1
    assert outer[0].ok is False
    errors = [event for event in events if isinstance(event, Error)]
    assert len(errors) == 1
    assert errors[0].code == "usage_limit_exceeded"
