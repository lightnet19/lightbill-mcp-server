import importlib
import re
from pathlib import Path

import pytest
from fastmcp import Client

from lightbill_mcp_server import server as s

ENV = ["LIGHTBILL_READ_ONLY", "LIGHTBILL_ALLOW_ADMIN", "LIGHTBILL_ENABLE_RAW_API"]


@pytest.fixture
def load(monkeypatch):
    def _load(**env):
        for k in ENV:
            monkeypatch.delenv(k, raising=False)
        for k, v in env.items():
            monkeypatch.setenv(k, v)
        return importlib.reload(s)
    yield _load
    for k in ENV:
        monkeypatch.delenv(k, raising=False)
    importlib.reload(s)


async def listed(mod):
    async with Client(mod.mcp) as c:
        return {t.name: t for t in await c.list_tools()}


def test_every_tool_is_classified():
    src = Path(s.__file__).read_text()
    defined = set(re.findall(r"^@tool\nasync def (lb_\w+)", src, re.M))
    assert len(defined) == 134
    assert defined == set(s._TIERS) | set(s._RAW_TOOLS)
    assert set(s._TIERS.values()) == {"read", "write", "admin"}


async def test_default_is_read_only(load):
    tools = await listed(load())
    assert tools and all(t.annotations.readOnlyHint for t in tools.values())
    assert len(tools) == sum(v == "read" for v in s._TIERS.values())
    assert "lb_api_get" not in tools and "lb_customer_delete" not in tools


async def test_write_mode_hides_admin(load):
    tools = await listed(load(LIGHTBILL_READ_ONLY="0"))
    assert "lb_customer_update" in tools
    assert not any(n for n, v in s._TIERS.items() if v == "admin" and n in tools)


async def test_admin_requires_both_flags(load):
    assert "lb_customer_delete" not in await listed(load(LIGHTBILL_ALLOW_ADMIN="1"))  # READ_ONLY masih 1
    tools = await listed(load(LIGHTBILL_READ_ONLY="0", LIGHTBILL_ALLOW_ADMIN="1"))
    assert len(tools) == 132  # semua kecuali dua tool generik
    assert tools["lb_customer_delete"].annotations.destructiveHint is True
    assert tools["lb_customer_update"].annotations.destructiveHint is False
    assert tools["lb_dashboard"].annotations.readOnlyHint is True


async def test_raw_api_gate(load):
    tools = await listed(load(LIGHTBILL_ENABLE_RAW_API="1"))
    assert "lb_api_get" in tools and "lb_api_post" not in tools  # post = admin, READ_ONLY masih 1
    tools = await listed(load(LIGHTBILL_READ_ONLY="0", LIGHTBILL_ALLOW_ADMIN="1", LIGHTBILL_ENABLE_RAW_API="1"))
    assert len(tools) == 134


async def test_unknown_tool_fails_import(load):
    with pytest.raises(KeyError):
        s.tool(type("f", (), {"__name__": "lb_unclassified"}))
