"""Exercise real aiohttp streaming, redirects and throttling against local servers."""

import asyncio
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from unittest.mock import patch

import aiohttp
import pytest
from aiohttp import web

from custom_components.mempool.api import (
    MempoolApiClient,
    MempoolApiConnectionError,
    MempoolApiError,
    MempoolApiResponseError,
    retry_delay,
)
from custom_components.mempool.validation import InvalidData

from .conftest import FEES

pytestmark = pytest.mark.usefixtures("socket_enabled")


async def local_client(aiohttp_server, handler, session):
    app = web.Application()
    app.router.add_route("GET", "/{path:.*}", handler)
    server = await aiohttp_server(app)
    return MempoolApiClient(str(server.make_url("/")), session, allow_http=True)


async def test_real_json_and_plain_block(aiohttp_server):
    async def handler(request):
        if request.path.endswith("/tip/hash"):
            return web.Response(text="a" * 64 + "\n")
        if "/block/" in request.path:
            return web.json_response({"height": 900000})
        return web.json_response(FEES)

    async with aiohttp.ClientSession() as session:
        client = await local_client(aiohttp_server, handler, session)
        assert await client.async_get_fees() == FEES
        assert await client.async_get_latest_block() == {"height": 900000}


async def test_404_fallback_is_cached_but_503_is_not_hidden(aiohttp_server):
    calls = []
    status = 404

    async def handler(request):
        calls.append(request.path)
        if request.path.endswith("precise"):
            return web.Response(status=status)
        return web.json_response(FEES)

    async with aiohttp.ClientSession() as session:
        client = await local_client(aiohttp_server, handler, session)
        await client.async_get_fees()
        await client.async_get_fees()
        assert sum(path.endswith("precise") for path in calls) == 1
        status = 503
        client._precise_fees_supported = True
        with pytest.raises(MempoolApiResponseError) as error:
            await client.async_get_fees()
        assert error.value.status == 503


async def test_redirect_is_never_followed(aiohttp_server):
    calls = []

    async def handler(request):
        calls.append(request.path)
        return web.Response(status=302, headers={"Location": "/secret"})

    async with aiohttp.ClientSession() as session:
        client = await local_client(aiohttp_server, handler, session)
        with pytest.raises(MempoolApiResponseError):
            await client.async_get_fees()
    assert calls == ["/api/v1/fees/precise"]


@pytest.mark.parametrize("chunked", [False, True])
async def test_size_cap_with_or_without_content_length(aiohttp_server, chunked):
    async def handler(request):
        if not chunked:
            return web.Response(body=b"x" * 200)
        response = web.StreamResponse(headers={"Content-Type": "application/json"})
        await response.prepare(request)
        await response.write(b"x" * 200)
        await response.write_eof()
        return response

    async with aiohttp.ClientSession() as session:
        client = await local_client(aiohttp_server, handler, session)
        with pytest.raises(MempoolApiError, match="size limit"):
            await client._get("/test", limit=100)


async def test_compressed_payload_is_rejected_without_decompression(aiohttp_server):
    async def handler(request):
        assert request.headers["Accept-Encoding"] == "identity"
        return web.Response(body=b"invalid gzip", headers={"Content-Encoding": "gzip"})

    async with aiohttp.ClientSession() as session:
        client = await local_client(aiohttp_server, handler, session)
        with pytest.raises(MempoolApiError, match="Encoded response"):
            await client.async_get_fees()


async def test_rate_limit_blocks_new_client_with_shared_state(aiohttp_server):
    calls = []

    async def handler(request):
        calls.append(request.path)
        return web.Response(status=429, headers={"Retry-After": "900"})

    async with aiohttp.ClientSession() as session:
        client = await local_client(aiohttp_server, handler, session)
        with pytest.raises(MempoolApiResponseError) as error:
            await client.async_get_fees()
        assert 895 < error.value.retry_after <= 900
        second = MempoolApiClient(
            client._base_url, session, allow_http=True, rate_limit=client._rate_limit
        )
        with pytest.raises(MempoolApiResponseError):
            await second.async_get_prices()
        assert len(calls) == 1


def test_retry_after_formats_and_bounds():
    assert retry_delay("900") == 900
    assert retry_delay("999999999") == 86400
    assert retry_delay("bad") == 300
    assert retry_delay(None) == 300
    date = format_datetime(datetime.now(UTC) + timedelta(seconds=900), usegmt=True)
    assert 895 < retry_delay(date) <= 900


async def test_timeout_and_exception_text_are_safe(aiohttp_server):
    async def handler(request):
        await asyncio.sleep(0.1)
        return web.json_response(FEES)

    async with aiohttp.ClientSession() as session:
        client = await local_client(aiohttp_server, handler, session)
        with patch("custom_components.mempool.api.REQUEST_TIMEOUT", 0.01):
            with pytest.raises(MempoolApiConnectionError) as error:
                await client.async_get_fees()
        assert "127.0.0.1" not in str(error.value)
        assert error.value.__suppress_context__


async def test_invalid_json_and_wrong_backend_are_rejected(aiohttp_server):
    async def handler(request):
        return web.json_response({})

    async with aiohttp.ClientSession() as session:
        client = await local_client(aiohttp_server, handler, session)
        with pytest.raises(InvalidData):
            await client.async_get_backend_info()
