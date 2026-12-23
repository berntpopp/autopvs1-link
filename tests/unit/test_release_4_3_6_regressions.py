"""Regression tests for the upstream throttle, metric labels, logging and recoder faults."""

from __future__ import annotations

import json
import subprocess
import sys

import httpx
import pytest
from fastapi.testclient import TestClient

from autopvs1_link.api.client_manager import ClientManager
from autopvs1_link.api.egress import EgressDeniedError
from autopvs1_link.api.variant_recoder import RecoderUnavailableError, VariantRecoderClient
from autopvs1_link.config import settings
from autopvs1_link.mcp.tools import _pvs1_runners


@pytest.fixture
def allow_upstreams(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings.api, "egress_mode", "allowlist")
    monkeypatch.setattr(
        settings.api,
        "allowed_upstream_origins",
        "https://autopvs1.bgi.com,https://rest.ensembl.org",
    )
    monkeypatch.setattr(settings.api, "retry_delay", 0.1)


def _fresh_manager(monkeypatch: pytest.MonkeyPatch) -> ClientManager:
    manager = ClientManager()
    monkeypatch.setattr(manager, "_client", None)
    return manager


async def test_managed_client_waits_for_a_slot_before_every_attempt(
    allow_upstreams: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The service path (``get_client``) applies the upstream delay, retries included."""
    manager = _fresh_manager(monkeypatch)
    events: list[str] = []

    async def slot() -> None:
        events.append("slot")

    async def flaky(*args: object, **kwargs: object) -> httpx.Response:
        events.append("request")
        if events.count("request") == 1:
            raise httpx.ReadError("dropped connection")
        return httpx.Response(200, request=httpx.Request("GET", "https://autopvs1.bgi.com/"))

    monkeypatch.setattr(manager, "_rate_limit", slot)
    monkeypatch.setattr(httpx.AsyncClient, "request", flaky)
    client = await manager.get_client()
    try:
        await client._fetch("https://autopvs1.bgi.com/variant/hg19/X-1-A-T")
    finally:
        await client.close()
    assert events == ["slot", "request", "slot", "request"]


async def test_denied_egress_does_not_wait_for_a_slot(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings.api, "egress_mode", "disabled")
    manager = _fresh_manager(monkeypatch)

    async def slot() -> None:
        raise AssertionError("a denied request must not take a rate-limit slot")

    monkeypatch.setattr(manager, "_rate_limit", slot)
    client = await manager.get_client()
    try:
        with pytest.raises(EgressDeniedError):
            await client._fetch("https://autopvs1.bgi.com/variant/hg19/X-1-A-T")
    finally:
        await client.close()


async def test_zero_max_retries_still_makes_one_attempt(
    allow_upstreams: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings.api, "max_retries", 0)
    manager = _fresh_manager(monkeypatch)
    monkeypatch.setattr(manager, "_request_delay", 0.0)

    async def ok(*args: object, **kwargs: object) -> httpx.Response:
        return httpx.Response(200, request=httpx.Request("GET", "https://autopvs1.bgi.com/"))

    monkeypatch.setattr(httpx.AsyncClient, "request", ok)
    client = await manager.get_client()
    try:
        response = await client._fetch("https://autopvs1.bgi.com/variant/hg19/X-1-A-T")
    finally:
        await client.close()
    assert response.status_code == 200


def test_metrics_label_the_route_template_not_the_variant() -> None:
    import autopvs1_link.server_manager as sm

    with TestClient(sm.create_app()) as client:
        client.get("/api/variant/hg19/13-32398489-A-SECRETVARIANT")
        client.get("/no-such-path/SECRETSCAN")
        client.get("/health")
        body = client.get("/metrics").text
    assert "SECRETVARIANT" not in body
    assert "SECRETSCAN" not in body
    assert 'route="/health"' in body
    assert 'route="<unmatched>"' in body


@pytest.mark.parametrize("status", [401, 403, 408])
async def test_recoder_refusal_is_unavailable_not_unknown_variant(
    allow_upstreams: None, monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    async def refused(*args: object, **kwargs: object) -> httpx.Response:
        return httpx.Response(status, request=httpx.Request("GET", "https://rest.ensembl.org/"))

    monkeypatch.setattr(httpx.AsyncClient, "request", refused)
    with pytest.raises(RecoderUnavailableError):
        await VariantRecoderClient().recode("rs80357906", "hg38")


async def test_denied_resolver_is_a_per_item_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """One rsID must not abort a whole bulk call when the resolver is not allowlisted."""

    async def denied(*args: object, **kwargs: object) -> object:
        raise EgressDeniedError("outbound origin is not allowlisted")

    monkeypatch.setattr(_pvs1_runners, "resolve_or_normalize_variant_id", denied)
    data, warnings, error = await _pvs1_runners.run_variant_pvs1(
        genome_build="hg38",
        variant_id="rs80357906",
        response_mode="summary",
        include_unmet=None,
    )
    assert data is None
    assert warnings == []
    assert error is not None
    assert error.code == "external_egress_disabled"


def test_json_logs_are_valid_json_on_stderr_only() -> None:
    """stdout carries the MCP protocol on stdio; a log line must be JSON, not ``b'...'``."""
    code = (
        "import structlog\n"
        "from autopvs1_link.config import settings\n"
        "settings.logging.json_format = True\n"
        "settings.logging.level = 'INFO'\n"
        "import autopvs1_link.unified_server\n"
        "structlog.get_logger('probe').info('probe-event')\n"
    )
    done = subprocess.run(  # noqa: S603 - fixed argv, no external input
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, timeout=120
    )
    assert done.stdout == ""
    line = next(line for line in done.stderr.splitlines() if "probe-event" in line)
    assert json.loads(line)["event"] == "probe-event"
