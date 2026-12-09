# -*- coding: utf-8 -*-
"""find_by_ingredients（冰箱模式）的行为验收测试（先写断言，再实现）。

覆盖：MCP 工具注册、番茄/西红柿与猪肉/猪里脊别名、只报鸡蛋时的近似匹配、
基础调味不误报为缺主料、标题关键食材不可省略、未知食材空结果、limit 截断。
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


def _item(result: dict, title: str) -> dict:
    for item in result["recipes"]:
        if item["title"] == title:
            return item
    raise AssertionError(f"{title} 不在结果中：{[i['title'] for i in result['recipes']]}")


def test_tool_list_includes_find_by_ingredients():
    async def go():
        async with Client(server.mcp) as client:
            return await client.list_tools()

    names = {t.name for t in asyncio.run(go())}
    assert len(names) == 7, f"工具数应为 7，实际 {names}"
    assert "find_by_ingredients" in names


def test_tomato_egg_uses_alias_and_marks_ready():
    result = server._find_by_ingredients(["番茄", "鸡蛋"])
    item = _item(result, "西红柿炒鸡蛋")
    assert item["ready"] is True
    assert item["missing"] == []
    assert {"鸡蛋", "西红柿"} <= set(item["matched"])
    assert "葱" in item["optional_missing"], item["optional_missing"]
    assert result["ready_count"] >= 2, result


def test_pork_matches_recipe_specific_cut():
    result = server._find_by_ingredients(["青椒", "猪肉"])
    item = _item(result, "青椒肉丝")
    assert item["ready"] is True
    assert item["missing"] == []
    assert {"猪里脊", "青椒"} <= set(item["matched"])


def test_egg_only_returns_ready_and_near_matches():
    result = server._find_by_ingredients(["鸡蛋"])
    ready_titles = [i["title"] for i in result["recipes"] if i["ready"]]
    assert "蒸水蛋" in ready_titles
    tomato = _item(result, "西红柿炒鸡蛋")
    assert tomato["ready"] is False
    assert tomato["missing"] == ["西红柿"]
    assert all(len(i["missing"]) <= 2 for i in result["recipes"])
    assert result["recipes"][0]["title"] == "蒸水蛋", result["recipes"][0]


def test_max_missing_zero_only_ready():
    result = server._find_by_ingredients(["鸡蛋"], max_missing=0)
    assert result["recipes"]
    assert all(i["ready"] and not i["missing"] for i in result["recipes"])


def test_basic_seasonings_do_not_show_as_missing():
    result = server._find_by_ingredients(["番茄", "鸡蛋"])
    item = _item(result, "西红柿炒鸡蛋")
    assert "盐" not in item["missing"]
    assert "油" not in item["missing"]
    assert all(x in item["optional_missing"] for x in ("葱", "蒜"))


def test_flavour_paste_is_still_required():
    result = server._find_by_ingredients(["嫩豆腐", "牛肉末"])
    item = _item(result, "麻婆豆腐")
    assert item["ready"] is False
    assert "郫县豆瓣酱" in item["missing"]


def test_garlic_is_required_when_in_recipe_title():
    result = server._find_by_ingredients(["油麦菜"])
    item = _item(result, "蒜蓉油麦菜")
    assert item["ready"] is False
    assert "蒜" in item["missing"], item


def test_unknown_ingredient_returns_empty():
    result = server._find_by_ingredients(["巧克力"])
    assert result["total"] == 0
    assert result["recipes"] == []


def test_limit_is_applied():
    result = server._find_by_ingredients(["鸡蛋"], limit=2)
    assert len(result["recipes"]) == 2
    assert result["total"] >= 2


def test_empty_ingredients_returns_error():
    assert server._find_by_ingredients([]).get("error")


def test_mcp_payload_contains_ready_recipe():
    result = _call_tool("find_by_ingredients", {"query": {"ingredients": ["番茄", "鸡蛋"], "limit": 5}})
    payload = json.loads(result.content[0].text)
    assert "error" not in payload
    assert payload["recipes"][0]["title"] == "西红柿炒鸡蛋"
    assert payload["recipes"][0]["ready"] is True
