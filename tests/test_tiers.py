import importlib
import re
from pathlib import Path

import pytest
from fastmcp import Client

from lightbill_mcp_server import core, server as s
from lightbill_mcp_server.permissions import TOOL_PERMISSIONS

ENV = ["LIGHTBILL_READ_ONLY", "LIGHTBILL_ALLOW_ADMIN", "LIGHTBILL_ENABLE_RAW_API"]
TOTAL = 138


def _reload():
    importlib.reload(core)
    return importlib.reload(s)


@pytest.fixture
def load(monkeypatch):
    def _load(**env):
        for k in ENV:
            monkeypatch.delenv(k, raising=False)
        for k, v in env.items():
            monkeypatch.setenv(k, v)
        return _reload()
    yield _load
    for k in ENV:
        monkeypatch.delenv(k, raising=False)
    _reload()


async def listed(mod):
    async with Client(mod.mcp) as c:
        return {t.name: t for t in await c.list_tools()}


def count(tier):
    return sum(v == tier for k, v in s.TIERS.items() if k not in s.RAW_TOOLS)


def _ann(tools):
    """Normalisasi ToolAnnotations: fastmcp baru memakai camelCase, lama snake_case."""
    out = {}
    for name, t in tools.items():
        a = t.annotations
        out[name] = {
            "read": getattr(a, "read_only_hint", getattr(a, "readOnlyHint", False)),
            "destructive": getattr(a, "destructive_hint", getattr(a, "destructiveHint", False)),
        }
    return out


def test_every_tool_is_classified_and_mapped():
    src = Path(s.__file__).read_text()
    defined = set(re.findall(r'^@tool\("\w+"(?:, raw=True)?\)\nasync def (lb_\w+)', src, re.M))
    assert len(defined) == TOTAL
    assert defined == set(s.TIERS)
    assert defined == set(TOOL_PERMISSIONS)       # tidak ada izin usang / tool tanpa izin
    assert s.RAW_TOOLS == {"lb_api_get", "lb_api_post"}


def test_owner_tools_are_admin_tier():
    # MANAGE_PAYMENT_SETTINGS & RESTORE_BACKUP butuh sesi owner (AI key hanya admin),
    # jadi tool ada di tier admin dan mengandalkan _owner_token() saat 403.
    assert s.TIERS["lb_payment_gateway_set"] == "admin"
    assert s.TIERS["lb_backup_restore"] == "admin"
    assert {"lb_payment_gateway_set", "lb_backup_restore"}.isdisjoint(s.RAW_TOOLS)


async def test_default_is_read_only(load):
    tools = await listed(load())
    assert len(tools) == count("read")
    assert all(v["read"] for v in _ann(tools).values())
    assert "lb_api_get" not in tools and "lb_customer_delete" not in tools


async def test_description_carries_permission(load):
    tools = await listed(load())
    assert tools["lb_list_customers"].description.endswith("Izin LightBill: VIEW_CUSTOMERS")


async def test_write_mode_hides_admin(load):
    tools = await listed(load(LIGHTBILL_READ_ONLY="0"))
    assert len(tools) == count("read") + count("write")
    assert "lb_customer_update" in tools and "lb_customer_delete" not in tools


async def test_admin_requires_both_flags(load):
    assert "lb_customer_delete" not in await listed(load(LIGHTBILL_ALLOW_ADMIN="1"))
    tools = await listed(load(LIGHTBILL_READ_ONLY="0", LIGHTBILL_ALLOW_ADMIN="1"))
    assert len(tools) == TOTAL - 2
    a = _ann(tools)
    assert a["lb_customer_delete"]["destructive"] is True
    assert a["lb_customer_update"]["destructive"] is False
    assert a["lb_dashboard"]["read"] is True


async def test_raw_api_gate(load):
    tools = await listed(load(LIGHTBILL_ENABLE_RAW_API="1"))
    assert "lb_api_get" in tools and "lb_api_post" not in tools
    tools = await listed(load(LIGHTBILL_READ_ONLY="0", LIGHTBILL_ALLOW_ADMIN="1", LIGHTBILL_ENABLE_RAW_API="1"))
    assert len(tools) == TOTAL


def test_unmapped_tool_fails():
    async def lb_unmapped(): ...
    with pytest.raises(KeyError):
        core.tool("read")(lb_unmapped)
    core.TIERS.pop("lb_unmapped", None)


def test_unknown_tier_fails():
    with pytest.raises(ValueError):
        core.tool("superuser")
