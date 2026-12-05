import httpx
import pytest

from lightbill_mcp_server import core


@pytest.fixture
def api(monkeypatch):
    """Ganti HTTP client dengan MockTransport.

    api.calls  : daftar request yang masuk
    api.state  : respons default (status/json/text)
    api.routes : {(METHOD, path): json} respons khusus per route (mis. GET daftar untuk merge)
    """
    monkeypatch.setenv("LIGHTBILL_API_KEY", "test-key")
    monkeypatch.setenv("LIGHTBILL_BASE_URL", "https://lb.example")
    calls: list[httpx.Request] = []
    state = {"status": 200, "json": {"ok": True}, "text": None}
    routes: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        key = (request.method, request.url.path)
        if key in routes:
            return httpx.Response(200, json=routes[key])
        if state["text"] is not None:
            return httpx.Response(state["status"], text=state["text"])
        return httpx.Response(state["status"], json=state["json"])

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(core, "_client", client)
    api.calls, api.state, api.routes = calls, state, routes
    return api
