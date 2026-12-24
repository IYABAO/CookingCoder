# CookingCoder MCP Server 🍳

把 `recipes/` 菜谱库封装成 **LLM 可调用的 MCP 工具**。配合 Claude Code / Cursor / 任意 MCP 客户端，AI 可以直接回答"今晚吃什么""红烧排骨怎么做"。

## 功能

| 工具 | 说明 |
| --- | --- |
| `get_recipe` | 按菜名查菜谱（完整食材 + 步骤） |
| `list_recipes` | 按标签/难度筛选菜谱 |
| `search_by_constraint` | 自然语言约束查询（如“30分钟内、川菜、下饭”） |
| `recommend_recipe` | 随机推荐一道菜（可限定难度/菜系/口味/人群/技法/耗时档） |
| `get_weekly_plan` | 本周及后续几周的推荐（按 `recipes/_index.md` 轮换） |
| `get_shopping_list` | 本周（可多周）买菜清单：合并同名食材、按采购分区、输出 Markdown 勾选表 |
| `find_by_ingredients` | 按冰箱现有食材反查能做的菜：主料齐 / 还缺几样 / 可省略的葱姜蒜 |

### `get_shopping_list` 用法

```json
{"query": {"weeks": 1}}
```

返回字段：`week / index / weeks / sections / item_count / markdown`。

- 食材从每道菜的「食材清单」表解析，`清水` 等无需采购项自动剔除。
- 同名食材单位一致时累加（`200g + 300g = 500g`、`3瓣 + 4瓣 = 7瓣`）；单位不同时如实并列（`1块 / 3片`）。
- `markdown` 可直接贴进手机备忘录当勾选清单，条数与 `item_count` 一致。
- 用量沿用菜谱原份量（2 人份为主），多人吃自行翻倍。

### `find_by_ingredients` 用法

```json
{"query": {"ingredients": ["番茄", "鸡蛋", "葱"], "max_missing": 2}}
```

返回字段：`ingredients / ready_count / total / recipes`。每道菜含：

- `ready`：主料齐，可直接做；
- `missing`：还缺的主料；
- `optional_missing`：缺葱姜蒜/基础调味，通常可省略；
- `matched`：已匹配的食材；`match_ratio`：主料匹配比例。

`番茄=西红柿`、`猪肉=猪里脊/五花肉/排骨`、`鸡蛋=蛋清` 等同义词自动归一；`蒜蓉油麦菜` 的蒜、`蜜汁鸡翅` 的蜂蜜不会被当作可省略项。

```python
fridge = await client.call_tool("find_by_ingredients", {"query": {"ingredients": ["番茄", "鸡蛋"]}})
print(fridge.content[0].text)
```

## 安装

```bash
cd mcp_server
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate    # macOS / Linux
pip install -e .
```

## 使用

### STDIO 模式（配合 Claude Code / Cursor）

```bash
python -m cookingcoder_mcp.server
```

在 Claude Code 中配置：

```json
{
  "mcpServers": {
    "cookingcoder": {
      "command": "python",
      "args": ["-m", "cookingcoder_mcp.server"],
      "cwd": "/path/to/CookingCoder/mcp_server"
    }
  }
}
```

### HTTP 模式

```bash
python -m cookingcoder_mcp.server --http
# http://0.0.0.0:8081/mcp
```

### Python 客户端调用

```python
import asyncio
from fastmcp import Client

async def main():
    async with Client("http://localhost:8081/mcp") as client:
        # 查菜谱
        res = await client.call_tool("get_recipe", {"query": {"name": "青椒肉丝"}})
        print(res.content[0].text)
        # 随机推荐（可按难度/菜系/口味/人群/技法/耗时档限定）
        rec = await client.call_tool("recommend_recipe", {"query": {"crowd": "孩子", "tech": "蒸", "time": "快手"}})
        print(rec.content[0].text)
        # 本周及后续四周推荐
        plan = await client.call_tool("get_weekly_plan", {"query": {"weeks": 4}})
        print(plan.content[0].text)
        # 本周买菜清单
        shopping = await client.call_tool("get_shopping_list", {"query": {"weeks": 1}})
        print(shopping.content[0].text)

asyncio.run(main())
```

## 目录结构

```
mcp_server/
├── pyproject.toml
└── cookingcoder_mcp/
    └── server.py        # MCP Server 主逻辑
```
