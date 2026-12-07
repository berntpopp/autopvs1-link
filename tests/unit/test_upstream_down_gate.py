"""Fail fast while the AutoPVS1 upstream is known to be unreachable (#202)."""

import httpx
import pytest

from autopvs1_link.api import autopvs1_client
from autopvs1_link.api.autopvs1_client import AutoPVS1Client, UpstreamDownError
from autopvs1_link.config import settings


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings.api, "egress_mode", "allowlist")
    monkeypatch.setattr(settings.api, "allowed_upstream_origins", "https://autopvs1.bgi.com")
    monkeypatch.setattr(settings.api, "max_retries", 2)
    monkeypatch.setattr(settings.api, "retry_delay", 0.1)
    return AutoPVS1Client()


@pytest.mark.asyncio
async def test_connect_failure_marks_down_and_next_call_skips_network(
    client: AutoPVS1Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = 0

    async def no_route(*args: object, **kwargs: object) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ConnectTimeout("no route")

    monkeypatch.setattr(httpx.AsyncClient, "request", no_route)
    try:
        with pytest.raises(httpx.ConnectTimeout):
            await client.get_variant_data("hg19", "X-82763936-A-T")
        assert calls == 2  # retries still run for the call that finds the outage

        with pytest.raises(UpstreamDownError):
            await client.get_variant_data("hg19", "X-82763936-A-T")
        assert calls == 2  # gated: no network, no retry
        # Mapped to upstream_unavailable by the tools' ``except httpx.RequestError``.
        assert issubclass(UpstreamDownError, httpx.RequestError)
        assert not issubclass(UpstreamDownError, httpx.TimeoutException)
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_gate_expires_and_success_clears_it(
    client: AutoPVS1Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = [1000.0]
    monkeypatch.setattr(autopvs1_client.time, "monotonic", lambda: now[0])
    client.mark_upstream(False)
    try:
        with pytest.raises(UpstreamDownError):
            await client.get_cnv_data("hg19", "1-100-200-DEL")

        now[0] += autopvs1_client.UPSTREAM_DOWN_TTL_SECONDS
        request = httpx.Request("GET", "https://autopvs1.bgi.com/")

        async def ok(*args: object, **kwargs: object) -> httpx.Response:
            return httpx.Response(200, request=request, text="<html></html>")

        monkeypatch.setattr(httpx.AsyncClient, "request", ok)
        response = await client._fetch("https://autopvs1.bgi.com/")
        assert response.status_code == 200
        assert client._down_until == 0.0
    finally:
        await client.close()


def test_connect_timeout_is_short() -> None:
    timeout = AutoPVS1Client().client.timeout
    assert timeout.connect == autopvs1_client.CONNECT_TIMEOUT_SECONDS
    assert timeout.read == settings.api.request_timeout


@pytest.mark.asyncio
async def test_health_probe_feeds_the_gate(
    client: AutoPVS1Client, monkeypatch: pytest.MonkeyPatch, mocker
) -> None:
    from unittest.mock import AsyncMock

    from autopvs1_link.mcp.tools import health_tool

    manager = mocker.MagicMock()
    manager.get_client = AsyncMock(return_value=client)
    mocker.patch.object(health_tool, "get_client_manager", AsyncMock(return_value=manager))

    async def no_route(*args: object, **kwargs: object) -> httpx.Response:
        raise httpx.ConnectError("no route")

    monkeypatch.setattr(httpx.AsyncClient, "request", no_route)
    try:
        assert await health_tool._probe_upstream() == (False, "unreachable")
        assert client._down_until > 0

        request = httpx.Request("HEAD", "https://autopvs1.bgi.com")

        async def up(*args: object, **kwargs: object) -> httpx.Response:
            return httpx.Response(405, request=request)

        monkeypatch.setattr(httpx.AsyncClient, "request", up)
        assert await health_tool._probe_upstream() == (True, "reachable")
        assert client._down_until == 0.0
    finally:
        await client.close()
