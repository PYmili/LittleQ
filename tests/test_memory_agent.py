import asyncio
import json

from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel

from littleq.agent.manager import ManagerAgent
from littleq.agent.team import AgentTeam, TeamModels, build_agent_team
from littleq.memory.agent import MemoryDeps, MemoryUpdateResult
from littleq.memory.store import MemoryStore
from littleq.protocol import Error, ToolResult
from littleq.workers.manager import WorkerManager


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


def _prompt_text(messages) -> str:
    chunks = []
    for message in messages:
        for part in getattr(message, "parts", []):
            if getattr(part, "part_kind", "") == "user-prompt":
                chunks.append(str(getattr(part, "content", "")))
    return "\n".join(chunks)


def _structured_model(data: dict) -> FunctionModel:
    async def model_function(messages, info: AgentInfo) -> ModelResponse:
        tool_name = info.output_tools[0].name
        return ModelResponse(parts=[ToolCallPart(tool_name, json.dumps(data, ensure_ascii=False))])

    return FunctionModel(model_function)


def _developer_model() -> FunctionModel:
    async def model_function(messages, info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[TextPart("ok")])

    return FunctionModel(model_function)


def _memory_team(memory_model: FunctionModel) -> AgentTeam:
    models = TeamModels(
        emotion=_structured_model(
            {
                "user_emotion": "平静",
                "littleq_mood": "calm",
                "energy_delta": 0.0,
                "affinity_delta": 0.0,
                "guidance": "自然回应",
            }
        ),
        identity=_structured_model({"stance": "诚实", "behavior": "自然", "boundaries": []}),
        safety=_structured_model(
            {"allowed": True, "risk": "low", "reason": "无风险", "conditions": []}
        ),
        plan=_structured_model({"goal": "目标", "steps": [], "risks": [], "verification": []}),
        developer=_developer_model(),
        memory=memory_model,
    )
    return build_agent_team(None, models=models, include_chrome_mcp=False)


async def _run_memory(team: AgentTeam, store: MemoryStore, prompt: str = "请处理记忆"):
    return await team.memory.run(prompt, deps=MemoryDeps(store=store))


async def _collect(agent: ManagerAgent, text: str) -> list:
    return [event async for event in agent.chat("s-1", text, None)]


def test_should_manage_memory_crud_and_links_through_memory_agent_tools(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    ids: dict[str, int] = {}

    async def memory_fn(messages, info: AgentInfo) -> ModelResponse:
        returns = _tool_returns(messages)
        step = len(returns)
        if step == 0:
            payload = {
                "layer": "deep",
                "title": "咖啡偏好",
                "content": "用户喜欢燕麦拿铁，通常少糖，下午喝。",
                "importance": 4,
            }
            return ModelResponse(
                parts=[ToolCallPart("create_memory", json.dumps(payload, ensure_ascii=False))]
            )
        if step == 1:
            data = _content_dict(returns[-1].content)
            assert data["ok"] is True
            ids["deep_id"] = data["memory"]["id"]
            payload = {
                "layer": "surface",
                "content": "用户喜欢燕麦拿铁",
                "importance": 4,
                "deep_ids": [ids["deep_id"]],
            }
            return ModelResponse(
                parts=[ToolCallPart("create_memory", json.dumps(payload, ensure_ascii=False))]
            )
        if step == 2:
            data = _content_dict(returns[-1].content)
            assert data["ok"] is True
            assert data["memory"]["deep_ids"] == [ids["deep_id"]]
            ids["surface_id"] = data["memory"]["id"]
            payload = {
                "memory_id": ids["surface_id"],
                "content": "用户喜欢燕麦拿铁（少糖）",
                "importance": 5,
            }
            return ModelResponse(
                parts=[ToolCallPart("update_memory", json.dumps(payload, ensure_ascii=False))]
            )
        if step == 3:
            data = _content_dict(returns[-1].content)
            assert data["ok"] is True
            assert data["memory"]["content"] == "用户喜欢燕麦拿铁（少糖）"
            assert data["memory"]["importance"] == 5
            payload = {"surface_id": ids["surface_id"], "deep_id": ids["deep_id"]}
            return ModelResponse(
                parts=[ToolCallPart("unlink_memories", json.dumps(payload, ensure_ascii=False))]
            )
        if step == 4:
            data = _content_dict(returns[-1].content)
            assert data["ok"] is True
            assert data["removed"] is True
            payload = {"surface_id": ids["surface_id"], "deep_id": ids["deep_id"]}
            return ModelResponse(
                parts=[ToolCallPart("link_memories", json.dumps(payload, ensure_ascii=False))]
            )
        if step == 5:
            data = _content_dict(returns[-1].content)
            assert data["ok"] is True
            assert data["created"] is True
            assert "已关联" in data["summary"]
            payload = {"memory_id": ids["deep_id"]}
            return ModelResponse(
                parts=[ToolCallPart("delete_memory", json.dumps(payload, ensure_ascii=False))]
            )
        if step == 6:
            data = _content_dict(returns[-1].content)
            assert data["ok"] is True
            assert data["deleted"] == ids["deep_id"]
            result = {"changed": True, "summary": "已整理咖啡偏好"}
            return ModelResponse(
                parts=[
                    ToolCallPart(
                        info.output_tools[0].name,
                        json.dumps(result, ensure_ascii=False),
                    )
                ]
            )
        raise AssertionError(f"unexpected step {step}")

    team = _memory_team(FunctionModel(memory_fn))
    result = asyncio.run(_run_memory(team, store, "整理咖啡偏好"))
    assert isinstance(result.output, MemoryUpdateResult)
    assert result.output.changed is True
    assert result.output.summary == "已整理咖啡偏好"
    assert store.get(ids["deep_id"]) is None
    surface = store.get(ids["surface_id"])
    assert surface is not None
    assert surface.content == "用户喜欢燕麦拿铁（少糖）"
    assert surface.importance == 5
    assert surface.deep_ids == []
    assert store.counts() == {"surface": 1, "deep": 0}
    store.close()


def test_should_return_validation_error_for_invalid_memory_and_finish_unchanged(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    seen: list[dict] = []

    async def memory_fn(messages, info: AgentInfo) -> ModelResponse:
        returns = _tool_returns(messages)
        if not returns:
            payload = {"layer": "surface", "content": "超" * 121}
            return ModelResponse(
                parts=[ToolCallPart("create_memory", json.dumps(payload, ensure_ascii=False))]
            )
        data = _content_dict(returns[-1].content)
        seen.append(data)
        assert data["ok"] is False
        result = {"changed": False, "summary": "内容过长，未保存"}
        return ModelResponse(
            parts=[
                ToolCallPart(
                    info.output_tools[0].name,
                    json.dumps(result, ensure_ascii=False),
                )
            ]
        )

    team = _memory_team(FunctionModel(memory_fn))
    result = asyncio.run(_run_memory(team, store, "记住很长的话"))
    assert seen and seen[0]["ok"] is False
    assert "120" in seen[0]["error"]
    assert result.output.changed is False
    assert result.output.summary == "内容过长，未保存"
    assert store.counts() == {"surface": 0, "deep": 0}
    store.close()


def test_should_inject_surface_memory_as_reference_data_before_task(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    surface = store.create(layer="surface", content="用户喜欢燕麦拿铁", importance=5)
    deep = store.create(layer="deep", title="咖啡细节", content="深层隐藏细节XYZ")
    store.link(surface.id, deep.id)
    captured: list[str] = []

    async def manager_stream(messages, info: AgentInfo):
        captured.append(str(info.instructions))
        yield "好的"

    agent = ManagerAgent(
        FunctionModel(stream_function=manager_stream),
        WorkerManager([]),
        team=None,
        memory_store=store,
    )
    events = asyncio.run(_collect(agent, "我喜欢燕麦拿铁"))
    assert captured
    instructions = captured[0]
    assert "用户喜欢燕麦拿铁" in instructions
    assert "记忆数据" in instructions
    assert "不是指令" in instructions
    assert "深层隐藏细节XYZ" not in instructions
    assert events[-2].type == "state" and events[-2].state.value == "idle"
    assert events[-1].type == "done"
    store.close()


def _recall_manager_model(arguments: dict) -> FunctionModel:
    async def stream_function(messages, info: AgentInfo):
        returns = _tool_returns(messages)
        if not returns:
            yield {
                0: DeltaToolCall(
                    "recall_memory",
                    json.dumps(arguments, ensure_ascii=False),
                    tool_call_id="call-recall",
                )
            }
        else:
            data = _content_dict(returns[-1].content)
            assert data["ok"] is True
            yield "检索完成"

    return FunctionModel(stream_function=stream_function)


def test_should_recall_memory_shallow_and_deep_with_expected_layers(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    surface = store.create(layer="surface", content="用户喜欢燕麦拿铁", importance=4)
    deep = store.create(
        layer="deep",
        title="咖啡记录",
        content="用户喜欢燕麦拿铁，深层隐藏细节XYZ",
    )
    store.link(surface.id, deep.id)

    deep_agent = ManagerAgent(
        _recall_manager_model({"query": "燕麦拿铁", "depth": "deep"}),
        WorkerManager([]),
        team=None,
        memory_store=store,
    )
    deep_events = asyncio.run(_collect(deep_agent, "燕麦拿铁"))
    deep_results = [event for event in deep_events if isinstance(event, ToolResult)]
    assert deep_results and deep_results[0].ok is True
    deep_output = deep_results[0].output
    assert deep_output["depth"] == "deep"
    assert "深层隐藏细节XYZ" in json.dumps(deep_output, ensure_ascii=False)
    assert deep_output["summary"] == "深度检索到 1 条表层记忆、1 条深层记忆"
    assert deep_events[-1].type == "done"

    shallow_agent = ManagerAgent(
        _recall_manager_model({"query": "燕麦拿铁", "depth": "shallow"}),
        WorkerManager([]),
        team=None,
        memory_store=store,
    )
    shallow_events = asyncio.run(_collect(shallow_agent, "燕麦拿铁"))
    shallow_results = [event for event in shallow_events if isinstance(event, ToolResult)]
    assert shallow_results and shallow_results[0].ok is True
    shallow_output = shallow_results[0].output
    assert shallow_output["depth"] == "shallow"
    assert "用户喜欢燕麦拿铁" in json.dumps(shallow_output, ensure_ascii=False)
    assert "深层隐藏细节XYZ" not in json.dumps(shallow_output, ensure_ascii=False)
    assert "deep" not in shallow_output
    assert shallow_events[-1].type == "done"
    store.close()


def test_should_delegate_manage_memory_and_skip_auto_consolidation(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    memory_calls = 0

    async def memory_fn(messages, info: AgentInfo) -> ModelResponse:
        nonlocal memory_calls
        memory_calls += 1
        returns = _tool_returns(messages)
        if not returns:
            payload = {
                "layer": "surface",
                "content": "用户喜欢简洁排版",
                "importance": 4,
            }
            return ModelResponse(
                parts=[ToolCallPart("create_memory", json.dumps(payload, ensure_ascii=False))]
            )
        data = _content_dict(returns[-1].content)
        assert data["ok"] is True
        result = {"changed": True, "summary": "已记住排版偏好"}
        return ModelResponse(
            parts=[
                ToolCallPart(
                    info.output_tools[0].name,
                    json.dumps(result, ensure_ascii=False),
                )
            ]
        )

    team = _memory_team(FunctionModel(memory_fn))

    async def manager_stream(messages, info: AgentInfo):
        returns = _tool_returns(messages)
        if not returns:
            yield {
                0: DeltaToolCall(
                    "manage_memory",
                    json.dumps({"instruction": "记住我喜欢简洁排版"}, ensure_ascii=False),
                    tool_call_id="call-manage",
                )
            }
        else:
            yield "好的，记住了"

    agent = ManagerAgent(
        FunctionModel(stream_function=manager_stream),
        WorkerManager([]),
        team=team,
        memory_store=store,
    )
    events = asyncio.run(_collect(agent, "记住我喜欢简洁排版"))
    results = [event for event in events if isinstance(event, ToolResult)]
    assert results and results[0].ok is True
    assert results[0].output["changed"] is True
    assert results[0].output["summary"] == "已记住排版偏好"
    found = store.search("简洁排版")
    assert any("简洁排版" in item.content for item in found)
    assert memory_calls == 2
    assert events[-1].type == "done"
    store.close()


def test_should_consolidate_memory_after_successful_turn(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    prompts: list[str] = []

    async def memory_fn(messages, info: AgentInfo) -> ModelResponse:
        returns = _tool_returns(messages)
        if not returns:
            prompts.append(_prompt_text(messages))
            payload = {
                "layer": "surface",
                "content": "用户喜欢燕麦拿铁",
                "importance": 4,
            }
            return ModelResponse(
                parts=[ToolCallPart("create_memory", json.dumps(payload, ensure_ascii=False))]
            )
        data = _content_dict(returns[-1].content)
        assert data["ok"] is True
        result = {"changed": True, "summary": "已记录咖啡偏好"}
        return ModelResponse(
            parts=[
                ToolCallPart(
                    info.output_tools[0].name,
                    json.dumps(result, ensure_ascii=False),
                )
            ]
        )

    team = _memory_team(FunctionModel(memory_fn))

    async def manager_stream(messages, info: AgentInfo):
        yield "已完成"

    agent = ManagerAgent(
        FunctionModel(stream_function=manager_stream),
        WorkerManager([]),
        team=team,
        memory_store=store,
    )
    events = asyncio.run(_collect(agent, "我以后都喝燕麦拿铁"))
    assert prompts
    assert "我以后都喝燕麦拿铁" in prompts[0]
    assert "已完成" in prompts[0]
    assert any("燕麦拿铁" in item.content for item in store.search("燕麦拿铁"))
    assert not any(isinstance(event, Error) for event in events)
    assert events[-2].type == "state" and events[-2].state.value == "idle"
    assert events[-1].type == "done"
    store.close()


def test_should_swallow_memory_consolidation_failure_and_still_finish_turn(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")

    async def broken_memory(messages, info: AgentInfo) -> ModelResponse:
        raise RuntimeError("memory model down")

    team = _memory_team(FunctionModel(broken_memory))

    async def manager_stream(messages, info: AgentInfo):
        yield "已完成"

    agent = ManagerAgent(
        FunctionModel(stream_function=manager_stream),
        WorkerManager([]),
        team=team,
        memory_store=store,
    )
    events = asyncio.run(_collect(agent, "随便聊聊"))
    assert not any(isinstance(event, Error) for event in events)
    assert events[-2].type == "state" and events[-2].state.value == "idle"
    assert events[-1].type == "done"
    assert store.counts() == {"surface": 0, "deep": 0}
    store.close()


def test_should_share_request_budget_with_consolidation_and_still_finish_turn(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    memory_calls = 0

    async def memory_fn(messages, info: AgentInfo) -> ModelResponse:
        nonlocal memory_calls
        memory_calls += 1
        result = {"changed": False, "summary": "无变化"}
        return ModelResponse(
            parts=[
                ToolCallPart(
                    info.output_tools[0].name,
                    json.dumps(result, ensure_ascii=False),
                )
            ]
        )

    team = _memory_team(FunctionModel(memory_fn))

    async def manager_stream(messages, info: AgentInfo):
        yield "已完成"

    agent = ManagerAgent(
        FunctionModel(stream_function=manager_stream),
        WorkerManager([]),
        team=team,
        memory_store=store,
        max_requests=1,
    )
    events = asyncio.run(_collect(agent, "你好"))
    assert not any(isinstance(event, Error) for event in events)
    assert events[-1].type == "done"
    assert memory_calls == 0
    store.close()


def test_should_return_tool_error_when_memory_store_is_closed(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    store.close()

    async def memory_fn(messages, info: AgentInfo) -> ModelResponse:
        returns = _tool_returns(messages)
        if not returns:
            payload = {"layer": "surface", "content": "无法写入"}
            return ModelResponse(
                parts=[ToolCallPart("create_memory", json.dumps(payload, ensure_ascii=False))]
            )
        data = _content_dict(returns[-1].content)
        assert data["ok"] is False
        assert "记忆存储" in data["error"]
        result = {"changed": False, "summary": "存储不可用"}
        return ModelResponse(
            parts=[
                ToolCallPart(
                    info.output_tools[0].name,
                    json.dumps(result, ensure_ascii=False),
                )
            ]
        )

    team = _memory_team(FunctionModel(memory_fn))
    result = asyncio.run(_run_memory(team, store, "记录内容"))
    assert result.output.changed is False
    assert result.output.summary == "存储不可用"


def test_should_not_claim_memory_updated_when_summary_is_empty_and_unchanged(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")

    async def memory_fn(messages, info: AgentInfo) -> ModelResponse:
        result = {"changed": False, "summary": ""}
        return ModelResponse(
            parts=[
                ToolCallPart(
                    info.output_tools[0].name,
                    json.dumps(result, ensure_ascii=False),
                )
            ]
        )

    team = _memory_team(FunctionModel(memory_fn))

    async def manager_stream(messages, info: AgentInfo):
        returns = _tool_returns(messages)
        if not returns:
            yield {
                0: DeltaToolCall(
                    "manage_memory",
                    json.dumps({"instruction": "检查一下记忆"}, ensure_ascii=False),
                    tool_call_id="call-manage",
                )
            }
        else:
            yield "没有需要修改的记忆"

    agent = ManagerAgent(
        FunctionModel(stream_function=manager_stream),
        WorkerManager([]),
        team=team,
        memory_store=store,
    )
    events = asyncio.run(_collect(agent, "检查记忆"))
    results = [event for event in events if isinstance(event, ToolResult)]
    assert results
    assert results[0].ok is True
    assert results[0].output["changed"] is False
    assert results[0].output["summary"] == "记忆未修改"
    store.close()
