# -*- coding: utf-8 -*-
"""recommend_recipe 人群/技法/耗时档三维筛选的行为验收测试（先写断言，再实现）。

背景：list_recipes 与 search_by_constraint 已覆盖五维筛选，推荐工具原先只暴露
难度/标签/菜系/口味，crowd/tech/time 三维被静默忽略。本文件锁定三维对齐后的行为：
- 单维过滤：返回菜必须命中对应标签；
- 三维组合：同时满足全部约束；
- 空池显式报错；
- MCP 工具层可接收 crowd/tech/time 入参。
"""
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "mcp_server"))

from fastmcp import Client  # noqa: E402
from cookingcoder_mcp import server  # noqa: E402


def _call_tool(name: str, arguments: dict):
    async def go():
        async with Client(server.mcp) as client:
            return await client.call_tool(name, arguments)

    return asyncio.run(go())


def _filter_pool(**filters) -> list[dict]:
    return server._filter_recipes(server._load_all_recipes(), filters)


def test_tool_list_still_seven():
    async def go():
        async with Client(server.mcp) as client:
            return await client.list_tools()

    names = {t.name for t in asyncio.run(go())}
    assert len(names) == 7, f"工具数应为 7，实际 {names}"
    assert "recommend_recipe" in names


def test_filter_by_crowd():
    pool = _filter_pool(crowd="孩子")
    assert pool, "crowd=孩子 应有匹配菜谱"
    for r in pool:
        assert "孩子" in r["meta"].get("crowd", []), r["title"]


def test_filter_by_tech():
    pool = _filter_pool(tech="蒸")
    assert pool, "tech=蒸 应有匹配菜谱"
    for r in pool:
        assert "蒸" in r["meta"].get("tech", []), r["title"]


def test_filter_by_time():
    pool = _filter_pool(time="快手")
    assert pool, "time=快手 应有匹配菜谱"
    for r in pool:
        assert r["meta"].get("time") == "快手", r["title"]


def test_filter_three_dimensions_combined():
    pool = _filter_pool(crowd="孩子", tech="蒸", time="快手")
    assert pool, "孩子+蒸+快手 应有交集"
    for r in pool:
        assert "孩子" in r["meta"].get("crowd", [])
        assert "蒸" in r["meta"].get("tech", [])
        assert r["meta"].get("time") == "快手"


def test_filter_empty_pool_errors():
    # 健身 + 炸 无交集，必须显式空池，不能静默返回全量
    assert server._filter_recipes(server._load_all_recipes(), {"crowd": "健身", "tech": "炸"}) == []


def test_recommend_tool_accepts_new_dimensions():
    result = _call_tool("recommend_recipe", {"query": {"crowd": "孩子", "tech": "蒸", "time": "快手"}})
    payload = json.loads(result.content[0].text)
    assert "error" not in payload, payload
    meta = payload["meta"]
    assert "孩子" in meta.get("crowd", []), meta
    assert "蒸" in meta.get("tech", []), meta
    assert meta.get("time") == "快手", meta


def test_recommend_empty_pool_returns_error():
    result = _call_tool("recommend_recipe", {"query": {"crowd": "健身", "tech": "炸"}})
    payload = json.loads(result.content[0].text)
    assert payload.get("error"), "无交集组合必须返回 error"
