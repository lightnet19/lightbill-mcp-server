import httpx
import pytest

from lightbill_mcp_server import server


@pytest.fixture
def api(monkeypatch):
    """Ganti HTTP client dengan MockTransport; kembalikan daftar request yang masuk."""
    monkeypatch.setenv("LIGHTBILL_API_KEY", "test-key")
    monkeypatch.setenv("LIGHTBILL_BASE_URL", "https://lb.example")
    calls: list[httpx.Request] = []
    state = {"status": 200, "json": {"ok": True}, "text": None}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if state["text"] is not None:
            return httpx.Response(state["status"], text=state["text"])
        return httpx.Response(state["status"], json=state["json"])

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(server, "_client", client)
    api.calls, api.state = calls, state
    return api
