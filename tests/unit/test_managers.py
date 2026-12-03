"""Tests for ClientManager and ServiceManager singletons."""

import asyncio
import threading
import time

import httpx
import pytest

from autopvs1_link.api.autopvs1_client import AutoPVS1Client
from autopvs1_link.api.client_manager import ClientManager, get_client_manager, shutdown_clients
from autopvs1_link.api.variant_recoder import VariantRecoderClient, get_recoder_client
from autopvs1_link.config import settings
from autopvs1_link.services.service_manager import ServiceManager


@pytest.mark.asyncio
async def test_client_manager_singleton() -> None:
    a = ClientManager()
    b = ClientManager()
    assert a is b


@pytest.mark.asyncio
async def test_get_client_manager_returns_initialized_singleton() -> None:
    manager = await get_client_manager()
    assert isinstance(manager, ClientManager)


@pytest.mark.asyncio
async def test_client_manager_get_client_creates_one() -> None:
    manager = ClientManager()
    client = await manager.get_client()
    assert client is not None
    again = await manager.get_client()
    assert again is client


@pytest.mark.asyncio
async def test_client_manager_health_check() -> None:
    manager = ClientManager()
    health = await manager.health_check()
    assert "status" in health


@pytest.mark.asyncio
async def test_service_manager_singleton() -> None:
    a = ServiceManager()
    b = ServiceManager()
    assert a is b


@pytest.mark.asyncio
async def test_service_manager_health_check() -> None:
    manager = ServiceManager()
    health = await manager.health_check()
    assert "status" in health


@pytest.mark.asyncio
async def test_service_manager_get_cache_statistics() -> None:
    manager = ServiceManager()
    stats = await manager.get_cache_statistics()
    assert isinstance(stats, dict)


@pytest.mark.asyncio
async def test_service_manager_clear_all_caches() -> None:
    manager = ServiceManager()
    result = await manager.clear_all_caches()
    assert "status" in result


@pytest.mark.asyncio
async def test_client_manager_rate_limit_serializes_concurrent_callers(monkeypatch) -> None:
    manager = ClientManager()
    monkeypatch.setattr(manager, "_request_delay", 0.02)
    monkeypatch.setattr(manager, "_next_allowed", 0.0)

    start = time.monotonic()
    await asyncio.gather(*(manager._rate_limit() for _ in range(5)))
    elapsed = time.monotonic() - start

    # 5 callers with 20ms spacing require 4 intervals = >=80ms.
    assert elapsed >= 0.08


@pytest.mark.asyncio
async def test_variant_recoder_client_reuses_async_client_and_closes_on_shutdown(
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings.api, "egress_mode", "allowlist")
    monkeypatch.setattr(
        settings.api,
        "allowed_upstream_origins",
        "https://rest.ensembl.org",
    )

    seen_clients: list[httpx.AsyncClient] = []

    async def _fake_guarded_request(
        client: httpx.AsyncClient, policy, method: str, url: str, **kwargs
    ) -> httpx.Response:
        seen_clients.append(client)
        return httpx.Response(200, json=[], request=httpx.Request(method, url))

    monkeypatch.setattr(
        "autopvs1_link.api.variant_recoder.guarded_request",
        _fake_guarded_request,
    )

    recoder = get_recoder_client()
    assert isinstance(recoder, VariantRecoderClient)
    await recoder.recode("rs80357906", "hg38")
    await recoder.recode("rs80357906", "hg38")

    assert len(seen_clients) == 2
    assert seen_clients[0] is seen_clients[1]
    assert seen_clients[0].follow_redirects is False

    await shutdown_clients()
    assert seen_clients[0].is_closed is True


@pytest.mark.asyncio
async def test_autopvs1_client_offloads_html_parsing_to_worker_thread(monkeypatch) -> None:
    monkeypatch.setattr(settings.api, "egress_mode", "allowlist")
    monkeypatch.setattr(
        settings.api,
        "allowed_upstream_origins",
        "https://autopvs1.bgi.com",
    )
    client = AutoPVS1Client()
    main_thread_id = threading.get_ident()
    parse_thread_ids: list[int] = []

    async def _fake_guarded_request(*args, **kwargs) -> httpx.Response:
        return httpx.Response(
            200,
            text="<html><body><p>ok</p></body></html>",
            request=httpx.Request("GET", "https://autopvs1.bgi.com/variant/hg38/17-1-A-G"),
        )

    sentinel = object()

    def _capture_thread(self, soup, genome_build: str, variant_id: str):
        parse_thread_ids.append(threading.get_ident())
        return sentinel

    monkeypatch.setattr("autopvs1_link.api.autopvs1_client.guarded_request", _fake_guarded_request)
    monkeypatch.setattr(AutoPVS1Client, "_build_variant_data", _capture_thread)

    try:
        result = await client.get_variant_data("hg38", "17-1-A-G")
        assert result is sentinel
        assert len(parse_thread_ids) == 1
        assert parse_thread_ids[0] != main_thread_id
    finally:
        await client.close()
