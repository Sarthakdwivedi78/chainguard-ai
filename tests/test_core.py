import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient

from chainguard.agents import AnalystAgent, Pipeline, opcodes
from chainguard.api import app
from chainguard.evaluation import evaluate
from chainguard.memory import VectorMemory
from chainguard.models import AnalysisRequest
from chainguard.providers import Provider
from chainguard.rpc import NETWORKS, RPC
from chainguard.transport import Transport, UpstreamError

ADDRESS = "0x" + "1" * 40


@pytest.mark.parametrize("network", NETWORKS)
async def test_offline_pipeline(network):
    report = await Pipeline(RPC(None), Provider(None), VectorMemory()).analyze(
        AnalysisRequest(network=network, address=ADDRESS))
    assert report.risk_score == 40
    assert [f.id for f in report.findings] == ["delegatecall", "selfdestruct"]
    assert report.mode == "mock" and len(report.agent_trace) == 4


def test_push_data_is_not_opcode():
    assert list(opcodes("0x61fff400")) == [(0, 0x61), (3, 0)]
    assert not AnalystAgent().run({"code": "0x61fff400"})


def test_empty_code():
    assert AnalystAgent().run({"code": "0x"})[0].id == "empty-code"


def test_retrieval():
    assert VectorMemory().retrieve("DELEGATECALL proxy upgrade implementation")[0]["id"] == "delegatecall"
    assert VectorMemory([]).retrieve("anything") == []


async def test_synthetic_evaluation():
    result = await evaluate()
    assert result["passed"] == result["total"] == 10
    assert len({c["category"] for c in result["cases"]}) == 5


@pytest.mark.parametrize("status", [429, 500, 503])
async def test_retry_recovers(status):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(status if calls < 3 else 200, json={"ok": True})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        assert await Transport(client, delay=0).post("https://example.test", payload={}) == {"ok": True}
    assert calls == 3


@pytest.mark.parametrize("failure", ["timeout", "server", "invalid-json", "unauthorized"])
async def test_bounded_failure_and_redaction(failure):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        if failure == "timeout":
            raise httpx.ReadTimeout("sensitive-url-key")
        return httpx.Response({"server": 503, "invalid-json": 200, "unauthorized": 401}[failure],
                              text="sensitive-body-key")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(UpstreamError) as exc:
            await Transport(client, delay=0).post("https://example.test/secret", payload={})
    assert "sensitive" not in str(exc.value) and "secret" not in str(exc.value)
    assert calls == (3 if failure in {"timeout", "server"} else 1)


async def test_concurrency_limit():
    active = peak = 0

    async def handler(request):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        return httpx.Response(200, json={})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        transport = Transport(client, concurrency=2)
        await asyncio.gather(*(transport.post("https://example.test", payload={}) for _ in range(8)))
    assert peak == 2


@pytest.mark.parametrize("network", NETWORKS)
async def test_live_snapshot_pins_block(monkeypatch, network):
    calls = []
    monkeypatch.setenv(f"{network.upper()}_RPC_URL", "https://example.test")

    def handler(request):
        import json
        body = json.loads(request.content)
        calls.append(body)
        result = {"eth_chainId": hex(NETWORKS[network]), "eth_blockNumber": "0x123",
                  "eth_getCode": "0x6000", "eth_getBalance": "0x0"}[body["method"]]
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": result})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        snapshot = await RPC(Transport(client), "live").snapshot(network, ADDRESS)
    assert snapshot["block"] == "0x123"
    assert all(c["params"][-1] == "0x123" for c in calls if c["method"] in {"eth_getCode", "eth_getBalance"})


@pytest.mark.parametrize("reply", [{"id": 1, "result": "0xa"}, {"id": 1, "error": {}},
                                  {"id": 2, "result": "0x1"}, {"id": 1, "result": "invalid"}])
async def test_rpc_rejects_mismatch_and_malformed(monkeypatch, reply):
    monkeypatch.setenv("ETHEREUM_RPC_URL", "https://example.test")
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=reply))) as client:
        with pytest.raises(UpstreamError):
            await RPC(Transport(client), "live").snapshot("ethereum", ADDRESS)


async def test_write_methods_blocked():
    with pytest.raises(ValueError):
        await RPC(None).call("ethereum", "eth_sendRawTransaction", ["0x00"])


@pytest.mark.parametrize("name", ["openai", "anthropic"])
async def test_provider_adapters(monkeypatch, name):
    monkeypatch.setenv(f"{name.upper()}_API_KEY", "test-placeholder")
    monkeypatch.setenv(f"{name.upper()}_MODEL", "test-model")

    def handler(request):
        import json
        body = json.loads(request.content)
        assert body["model"] == "test-model"
        assert "tools" not in body
        if name == "openai":
            assert body["store"] is False
            assert request.headers["authorization"] == "Bearer test-placeholder"
            return httpx.Response(200, json={"output": [{"content": [{"type": "output_text", "text": "Review"}]}]})
        assert request.headers["x-api-key"] == "test-placeholder"
        return httpx.Response(200, json={"content": [{"type": "text", "text": "Review"}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        assert await Provider(Transport(client), name).review({"test": True}) == "Review"


@pytest.mark.parametrize("name", ["openai", "anthropic"])
async def test_provider_missing_credentials(monkeypatch, name):
    monkeypatch.delenv(f"{name.upper()}_API_KEY", raising=False)
    with pytest.raises(UpstreamError):
        await Provider(None, name).review({})


@pytest.mark.parametrize("name", ["openai", "anthropic"])
@pytest.mark.parametrize("reply", [{}, {"content": [], "output": []}])
async def test_provider_malformed_response(monkeypatch, name, reply):
    monkeypatch.setenv(f"{name.upper()}_API_KEY", "test-placeholder")
    monkeypatch.setenv(f"{name.upper()}_MODEL", "test-model")
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=reply))) as client:
        with pytest.raises(UpstreamError):
            await Provider(Transport(client), name).review({})


def test_api_upstream_failure(monkeypatch):
    monkeypatch.setenv("CHAINGUARD_MODE", "live")
    monkeypatch.setenv("CHAINGUARD_PROVIDER", "mock")
    monkeypatch.delenv("CHAINGUARD_API_TOKEN", raising=False)
    monkeypatch.delenv("ETHEREUM_RPC_URL", raising=False)
    with TestClient(app) as client:
        response = client.post("/analyze", json={"address": ADDRESS})
        assert response.status_code == 502
        assert response.json() == {"detail": "Configure an HTTPS RPC URL for this network"}


def test_api_validation_auth_and_report(monkeypatch):
    monkeypatch.setenv("CHAINGUARD_MODE", "mock")
    monkeypatch.setenv("CHAINGUARD_PROVIDER", "mock")
    monkeypatch.setenv("CHAINGUARD_API_TOKEN", "test-placeholder")
    with TestClient(app) as client:
        assert client.get("/health").json()["mode"] == "mock"
        assert client.post("/analyze", json={"address": ADDRESS}).status_code == 401
        headers = {"Authorization": "Bearer test-placeholder"}
        assert client.post("/analyze", json={"address": "bad"}, headers=headers).status_code == 422
        assert client.post("/analyze", json={"address": ADDRESS, "network": "unknown"}, headers=headers).status_code == 422
        response = client.post("/analyze", json={"address": ADDRESS}, headers=headers)
        assert response.status_code == 200 and response.json()["risk_score"] == 40
