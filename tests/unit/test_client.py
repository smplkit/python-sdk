# SPDX-License-Identifier: MIT

"""Basic tests for SDK client initialization."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from smplkit import AsyncSmplClient, SmplClient
from smplkit._events import EventStream


def test_smpl_client_init():
    client = SmplClient(api_key="sk_api_test", environment="test")
    assert client._api_key == "sk_api_test"


def test_smpl_client_has_config():
    client = SmplClient(api_key="sk_api_test", environment="test")
    assert hasattr(client, "config")


def test_async_smpl_client_init():
    client = AsyncSmplClient(api_key="sk_api_test", environment="test")
    assert client._api_key == "sk_api_test"


def test_async_smpl_client_has_config():
    client = AsyncSmplClient(api_key="sk_api_test", environment="test")
    assert hasattr(client, "config")


def test_smpl_client_default_import():
    """Verify the public import path works."""
    from smplkit import SmplClient as Client

    assert Client is not None


def test_async_smpl_client_default_import():
    """Verify the public import path works."""
    from smplkit import AsyncSmplClient as Client

    assert Client is not None


def test_smpl_client_context_manager():
    with SmplClient(api_key="sk_api_test", environment="test") as client:
        assert client._api_key == "sk_api_test"


def test_smpl_client_close():
    client = SmplClient(api_key="sk_api_test", environment="test")
    client.close()  # Should not raise


def test_async_smpl_client_context_manager():
    async def _run():
        async with AsyncSmplClient(api_key="sk_api_test", environment="test") as client:
            assert client._api_key == "sk_api_test"

    asyncio.run(_run())


def test_async_smpl_client_close():
    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        await client.close()

    asyncio.run(_run())


def test_smpl_client_close_with_existing_client():
    """Exercise close() when an httpx.Client has been created."""
    client = SmplClient(api_key="sk_api_test", environment="test")
    # Force the lazy client to be created by accessing it
    http_client = client._http_client.get_httpx_client()
    assert http_client is not None
    client.close()
    assert client._http_client._client is None


def test_smpl_client_close_idempotent():
    """Closing twice should not raise."""
    client = SmplClient(api_key="sk_api_test", environment="test")
    client.close()
    client.close()


def test_async_smpl_client_close_with_existing_client():
    """Exercise async close() when an httpx.AsyncClient has been created."""

    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        # Force the lazy async client to be created
        http_client = client._http_client.get_async_httpx_client()
        assert http_client is not None
        await client.close()
        assert client._http_client._async_client is None

    asyncio.run(_run())


def test_async_ensure_events_creates_and_starts():
    client = AsyncSmplClient(api_key="sk_api_test", environment="test")
    with patch.object(EventStream, "start"):
        ws = client._ensure_events()
        assert ws is not None
        assert client._events_manager is ws
        ws.start.assert_called_once()


def test_async_ensure_events_reuses_existing():
    client = AsyncSmplClient(api_key="sk_api_test", environment="test")
    with patch.object(EventStream, "start"):
        ws1 = client._ensure_events()
        ws2 = client._ensure_events()
        assert ws1 is ws2


def test_async_close_stops_events_manager():
    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        with patch.object(EventStream, "start"):
            ws = client._ensure_events()
        with patch.object(ws, "stop"):
            await client.close()
            ws.stop.assert_called_once()
        assert client._events_manager is None

    asyncio.run(_run())


def test_smpl_client_no_connect_method():
    """connect() has been removed from SmplClient."""
    client = SmplClient(api_key="sk_api_test", environment="test")
    assert not hasattr(client, "connect")


def test_wait_until_ready_returns_when_connected():
    client = SmplClient(api_key="sk_api_test", environment="test")
    with (
        patch.object(EventStream, "start"),
        patch.object(client.flags, "_ensure_connected"),
        patch.object(client.config, "_ensure_connected"),
    ):
        ws = client._ensure_events()
        ws._connection_status = "connected"
        client.wait_until_ready(timeout=1.0)
        client.flags._ensure_connected.assert_called_once()
        client.config._ensure_connected.assert_called_once()


def test_wait_until_ready_raises_on_timeout():
    import pytest as _pytest

    from smplkit import TimeoutError as SmplTimeoutError

    client = SmplClient(api_key="sk_api_test", environment="test")
    with (
        patch.object(EventStream, "start"),
        patch.object(client.flags, "_ensure_connected"),
        patch.object(client.config, "_ensure_connected"),
    ):
        ws = client._ensure_events()
        ws._connection_status = "disconnected"
        with _pytest.raises(SmplTimeoutError, match="stream did not connect"):
            client.wait_until_ready(timeout=0.1)


def test_async_wait_until_ready_returns_when_connected():
    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        with (
            patch.object(EventStream, "start"),
            patch.object(client.flags, "_ensure_connected", new=AsyncMock()),
            patch.object(client.config, "_ensure_connected", new=AsyncMock()),
        ):
            ws = client._ensure_events()
            ws._connection_status = "connected"
            await client.wait_until_ready(timeout=1.0)
            client.flags._ensure_connected.assert_awaited_once()
            client.config._ensure_connected.assert_awaited_once()

    asyncio.run(_run())


def test_async_wait_until_ready_raises_on_timeout():
    import pytest as _pytest

    from smplkit import TimeoutError as SmplTimeoutError

    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        with (
            patch.object(EventStream, "start"),
            patch.object(client.flags, "_ensure_connected", new=AsyncMock()),
            patch.object(client.config, "_ensure_connected", new=AsyncMock()),
        ):
            ws = client._ensure_events()
            ws._connection_status = "disconnected"
            with _pytest.raises(SmplTimeoutError, match="stream did not connect"):
                await client.wait_until_ready(timeout=0.1)

    asyncio.run(_run())


def test_async_smpl_client_no_connect_method():
    """connect() has been removed from AsyncSmplClient."""
    client = AsyncSmplClient(api_key="sk_api_test", environment="test")
    assert not hasattr(client, "connect")


@patch("smplkit.clients.gen_bulk_register_contexts.sync_detailed")
def test_service_context_deferred_until_first_op(mock_bulk):
    """Construction is side-effect-free: no registration thread, no flush timer,
    no phone-home until the first product op triggers ``_ensure_started``."""
    mock_bulk.return_value = MagicMock()

    client = SmplClient(api_key="sk_api_test", environment="test", service="my-svc")
    try:
        assert client._started is False
        assert client._init_thread is None
        assert client._flush_timer is None
        mock_bulk.assert_not_called()

        client._ensure_started()
        client._init_thread.join(timeout=2.0)

        mock_bulk.assert_called_once()
        body = mock_bulk.call_args.kwargs["body"]
        assert [c.type_ for c in body.contexts] == ["environment", "service"]
        assert body.contexts[0].key == "test"
        assert body.contexts[1].key == "my-svc"
    finally:
        client.close()


@patch("smplkit.clients.gen_bulk_register_contexts.sync_detailed")
def test_service_registration_failure_is_swallowed(mock_bulk):
    """A registration failure on first op is swallowed (fire-and-forget)."""
    mock_bulk.side_effect = Exception("network error")

    client = SmplClient(api_key="sk_api_test", environment="test", service="my-svc")
    try:
        client._ensure_started()
        client._init_thread.join(timeout=2.0)  # must not raise
        assert client._api_key == "sk_api_test"
    finally:
        client.close()


@patch("smplkit.clients.gen_bulk_register_contexts.sync_detailed")
def test_async_service_context_deferred_until_first_op(mock_bulk):
    """AsyncSmplClient also defers registration to the first op."""
    mock_bulk.return_value = MagicMock()

    client = AsyncSmplClient(api_key="sk_api_test", environment="test", service="my-svc")
    try:
        assert client._init_thread is None
        mock_bulk.assert_not_called()

        client._ensure_started()
        client._init_thread.join(timeout=2.0)

        mock_bulk.assert_called_once()
        body = mock_bulk.call_args.kwargs["body"]
        assert [c.type_ for c in body.contexts] == ["environment", "service"]
    finally:
        asyncio.run(client.close())


@patch("smplkit.clients.gen_bulk_register_contexts.sync_detailed")
def test_async_service_registration_failure_is_swallowed(mock_bulk):
    mock_bulk.side_effect = Exception("network error")

    client = AsyncSmplClient(api_key="sk_api_test", environment="test", service="my-svc")
    try:
        client._ensure_started()
        client._init_thread.join(timeout=2.0)
        assert client._api_key == "sk_api_test"
    finally:
        asyncio.run(client.close())


@patch("smplkit.clients.gen_bulk_register_contexts.asyncio_detailed")
def test_async_register_service_context_success(mock_bulk):
    """The async _register_service_context coroutine works end to end."""
    mock_bulk.return_value = MagicMock()

    client = AsyncSmplClient(api_key="sk_api_test", environment="test", service="my-svc")
    try:
        asyncio.run(client._register_service_context())
        mock_bulk.assert_called_once()
        body = mock_bulk.call_args.kwargs["body"]
        assert [c.type_ for c in body.contexts] == ["environment", "service"]
    finally:
        asyncio.run(client.close())


@patch("smplkit.clients.gen_bulk_register_contexts.asyncio_detailed")
def test_async_register_service_context_failure_swallowed(mock_bulk):
    """The async _register_service_context swallows exceptions."""
    mock_bulk.side_effect = Exception("network error")

    client = AsyncSmplClient(api_key="sk_api_test", environment="test", service="my-svc")
    try:
        asyncio.run(client._register_service_context())  # must not raise
    finally:
        asyncio.run(client.close())


@patch("smplkit.clients.gen_bulk_register_contexts.sync_detailed")
def test_ensure_started_is_idempotent(mock_bulk):
    """_ensure_started starts the machinery exactly once."""
    mock_bulk.return_value = MagicMock()
    client = SmplClient(api_key="sk_api_test", environment="test", service="my-svc")
    try:
        client._ensure_started()
        first_thread, first_timer = client._init_thread, client._flush_timer
        client._ensure_started()  # second call is a no-op
        assert client._init_thread is first_thread
        assert client._flush_timer is first_timer
        client._init_thread.join(timeout=2.0)
        mock_bulk.assert_called_once()
    finally:
        client.close()


@patch("smplkit.clients.gen_bulk_register_contexts.sync_detailed")
def test_ensure_started_is_noop_after_close(mock_bulk):
    """A late _ensure_started after close() never resurrects the machinery."""
    client = SmplClient(api_key="sk_api_test", environment="test", service="my-svc")
    client.close()
    client._ensure_started()
    assert client._started is False
    assert client._init_thread is None
    mock_bulk.assert_not_called()


@patch("smplkit.clients.gen_bulk_register_contexts.sync_detailed")
def test_register_only_environment_when_service_none(mock_bulk):
    """Phone-home registers only the environment when service is unset."""
    mock_bulk.return_value = MagicMock()
    client = SmplClient(api_key="sk_api_test", environment="test", service="my-svc")
    try:
        client._service = None
        client._register_service_context()
        body = mock_bulk.call_args.kwargs["body"]
        assert len(body.contexts) == 1
        assert body.contexts[0].type_ == "environment"
    finally:
        client.close()


@patch("smplkit.clients.gen_bulk_register_contexts.sync_detailed")
def test_register_only_service_when_environment_none(mock_bulk):
    """Phone-home registers only the service when environment is unset."""
    mock_bulk.return_value = MagicMock()
    client = SmplClient(api_key="sk_api_test", environment="test", service="my-svc")
    try:
        client._environment = None
        client._register_service_context()
        body = mock_bulk.call_args.kwargs["body"]
        assert len(body.contexts) == 1
        assert body.contexts[0].type_ == "service"
        assert body.contexts[0].key == "my-svc"
    finally:
        client.close()


@patch("smplkit.clients.gen_bulk_register_contexts.sync_detailed")
def test_register_skipped_when_env_and_service_both_none(mock_bulk):
    """Phone-home is skipped entirely for an audit/jobs-only customer (sync)."""
    client = SmplClient(api_key="sk_api_test", environment="test", service="my-svc")
    try:
        client._environment = None
        client._service = None
        client._register_service_context()
        mock_bulk.assert_not_called()
    finally:
        client.close()


@patch("smplkit.clients.gen_bulk_register_contexts.sync_detailed")
def test_async_register_sync_variant_skipped_when_both_none(mock_bulk):
    """The async client's sync-thread registration also skips when nothing is set."""
    client = AsyncSmplClient(api_key="sk_api_test", environment="test", service="my-svc")
    try:
        client._environment = None
        client._service = None
        client._register_service_context_sync()
        mock_bulk.assert_not_called()
    finally:
        asyncio.run(client.close())


@patch("smplkit.clients.gen_bulk_register_contexts.asyncio_detailed")
def test_async_register_coroutine_skipped_when_both_none(mock_bulk):
    """The async _register_service_context coroutine skips when nothing is set."""
    client = AsyncSmplClient(api_key="sk_api_test", environment="test", service="my-svc")
    try:
        client._environment = None
        client._service = None
        asyncio.run(client._register_service_context())
        mock_bulk.assert_not_called()
    finally:
        asyncio.run(client.close())


# ---------------------------------------------------------------------------
# base_domain / scheme tests
# ---------------------------------------------------------------------------


def test_smpl_client_default_urls():
    """Default URLs are production smplkit.com with https."""
    client = SmplClient(api_key="sk_api_test", environment="test")
    assert client._http_client._base_url == "https://config.smplkit.com"
    assert client._app_base_url == "https://app.smplkit.com"
    assert client.flags._flags_http._base_url == "https://flags.smplkit.com"
    assert client._app_http._base_url == "https://app.smplkit.com"
    assert client.logging._logging_http._base_url == "https://logging.smplkit.com"


def test_smpl_client_custom_base_domain():
    """Custom base_domain overrides all service URLs."""
    client = SmplClient(
        api_key="sk_api_test",
        environment="test",
        base_domain="localhost",
        scheme="http",
    )
    assert client._http_client._base_url == "http://config.localhost"
    assert client._app_base_url == "http://app.localhost"
    assert client.flags._flags_http._base_url == "http://flags.localhost"
    assert client._app_http._base_url == "http://app.localhost"
    assert client.logging._logging_http._base_url == "http://logging.localhost"


def test_smpl_client_custom_domain_ws_url():
    """_ensure_events uses the computed app URL."""
    client = SmplClient(
        api_key="sk_api_test",
        environment="test",
        base_domain="localhost",
        scheme="http",
    )
    with patch.object(EventStream, "start"):
        ws = client._ensure_events()
    assert ws._app_base_url == "http://app.localhost"


def test_async_smpl_client_default_urls():
    """AsyncSmplClient default URLs are production smplkit.com with https."""
    client = AsyncSmplClient(api_key="sk_api_test", environment="test")
    assert client._http_client._base_url == "https://config.smplkit.com"
    assert client._app_base_url == "https://app.smplkit.com"
    assert client.flags._flags_http._base_url == "https://flags.smplkit.com"
    assert client.logging._logging_http._base_url == "https://logging.smplkit.com"


def test_async_smpl_client_custom_base_domain():
    """AsyncSmplClient custom base_domain overrides all service URLs."""
    client = AsyncSmplClient(
        api_key="sk_api_test",
        environment="test",
        base_domain="localhost",
        scheme="http",
    )
    assert client._http_client._base_url == "http://config.localhost"
    assert client._app_base_url == "http://app.localhost"
    assert client.flags._flags_http._base_url == "http://flags.localhost"
    assert client._app_http._base_url == "http://app.localhost"
    assert client.logging._logging_http._base_url == "http://logging.localhost"


def test_async_smpl_client_custom_domain_ws_url():
    """AsyncSmplClient _ensure_events uses the computed app URL."""
    client = AsyncSmplClient(
        api_key="sk_api_test",
        environment="test",
        base_domain="localhost",
        scheme="http",
    )
    with patch.object(EventStream, "start"):
        ws = client._ensure_events()
    assert ws._app_base_url == "http://app.localhost"


def test_smpl_client_debug_enables_logger():
    """debug=True sets the smplkit logger to DEBUG level."""
    import logging

    smplkit_logger = logging.getLogger("smplkit")
    original_level = smplkit_logger.level
    try:
        smplkit_logger.setLevel(logging.WARNING)  # reset to non-DEBUG
        SmplClient(api_key="sk_api_test", environment="test", debug=True)
        assert smplkit_logger.level == logging.DEBUG
    finally:
        smplkit_logger.setLevel(original_level)


def test_async_smpl_client_debug_enables_logger():
    """debug=True sets the smplkit logger to DEBUG level for AsyncSmplClient."""
    import logging

    smplkit_logger = logging.getLogger("smplkit")
    original_level = smplkit_logger.level
    try:
        smplkit_logger.setLevel(logging.WARNING)  # reset to non-DEBUG
        AsyncSmplClient(api_key="sk_api_test", environment="test", debug=True)
        assert smplkit_logger.level == logging.DEBUG
    finally:
        smplkit_logger.setLevel(original_level)


def test_async_logging_client_stores_logging_base_url():
    """AsyncLoggingClient stores logging_base_url for the event-refresh thread."""
    client = AsyncSmplClient(
        api_key="sk_api_test",
        environment="test",
        base_domain="localhost",
        scheme="http",
    )
    assert client.logging._logging_base_url == "http://logging.localhost"


# ---------------------------------------------------------------------------
# set_context — per-request context management via contextvars
# ---------------------------------------------------------------------------


def test_set_context_stashes_into_contextvar():
    from smplkit import Context
    from smplkit.context import get_context

    client = SmplClient(api_key="sk_api_test", environment="test")
    client.set_context([Context("user", "u-1", plan="enterprise")])
    stashed = get_context()
    assert len(stashed) == 1
    assert stashed[0].type == "user"
    assert stashed[0].key == "u-1"


def test_set_context_with_block_reverts_on_exit():
    from smplkit import Context
    from smplkit.context import get_context

    client = SmplClient(api_key="sk_api_test", environment="test")
    client.set_context([Context("user", "outer")])
    with client.set_context([Context("user", "inner")]):
        assert get_context()[0].key == "inner"
    assert get_context()[0].key == "outer"


def test_set_context_nested_with_blocks_lifo():
    from smplkit import Context
    from smplkit.context import get_context

    client = SmplClient(api_key="sk_api_test", environment="test")
    client.set_context([Context("user", "outer")])
    with client.set_context([Context("user", "middle")]):
        with client.set_context([Context("user", "inner")]):
            assert get_context()[0].key == "inner"
        assert get_context()[0].key == "middle"
    assert get_context()[0].key == "outer"


def test_set_context_async_with_block_reverts_on_exit():
    from smplkit import Context
    from smplkit.context import get_context

    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        client.set_context([Context("user", "outer")])
        async with client.set_context([Context("user", "inner")]):
            assert get_context()[0].key == "inner"
        assert get_context()[0].key == "outer"

    asyncio.run(_run())


def test_async_set_context_stashes_into_contextvar():
    from smplkit import Context
    from smplkit.context import get_context

    client = AsyncSmplClient(api_key="sk_api_test", environment="test")
    client.set_context([Context("account", "acme", region="us")])
    stashed = get_context()
    assert stashed[0].type == "account"
    assert stashed[0].key == "acme"


def test_get_context_default_is_empty():
    from smplkit.context import _request_context, get_context

    # reset to default to defend against test ordering
    _request_context.set([])
    assert get_context() == []


# ---------------------------------------------------------------------------
# set_context — eager registration
# ---------------------------------------------------------------------------


def test_set_context_eagerly_registers():
    """``set_context([...])`` queues contexts for bulk registration."""
    from smplkit import Context

    client = SmplClient(api_key="sk_api_test", environment="test")
    try:
        client.set_context([Context("user", "u-1", plan="enterprise")])
        assert client.platform.contexts._buffer.pending_count >= 1
        assert client._started is True  # set_context triggers the lazy start
    finally:
        client.close()


def test_set_context_empty_does_not_register():
    """Empty context list is a no-op for registration."""
    from smplkit import Context  # noqa: F401  -- ensure side-effect-free import

    client = SmplClient(api_key="sk_api_test", environment="test")
    try:
        # Service context registration runs in a daemon thread; the local
        # registration buffer is unrelated to that.  An empty set_context
        # must not push anything.
        before = client.platform.contexts._buffer.pending_count
        client.set_context([])
        after = client.platform.contexts._buffer.pending_count
        assert after == before
    finally:
        client.close()


def test_async_set_context_eagerly_registers():
    """``AsyncSmplClient.set_context([...])`` queues contexts for bulk registration."""
    from smplkit import Context

    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        try:
            client.set_context([Context("account", "acme", region="us")])
            assert client.platform.contexts._buffer.pending_count >= 1
            assert client._started is True  # set_context triggers the lazy start
        finally:
            await client.close()

    asyncio.run(_run())


def test_async_set_context_empty_does_not_register():
    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        try:
            before = client.platform.contexts._buffer.pending_count
            client.set_context([])
            after = client.platform.contexts._buffer.pending_count
            assert after == before
        finally:
            await client.close()

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# Periodic flush timer — lifecycle
# ---------------------------------------------------------------------------


def test_smpl_client_first_op_starts_periodic_flush_timer():
    client = SmplClient(api_key="sk_api_test", environment="test")
    try:
        assert client._flush_timer is None  # lazy: not started at construction
        client._ensure_started()
        assert client._flush_timer is not None
        assert client._closed is False
    finally:
        client.close()


def test_smpl_client_close_cancels_timer_and_runs_final_flush():
    client = SmplClient(api_key="sk_api_test", environment="test")
    client._ensure_started()
    timer_before = client._flush_timer
    assert timer_before is not None
    with (
        patch.object(client.platform.contexts, "flush") as mock_ctx_flush,
        patch.object(client.flags, "flush") as mock_flag_flush,
        patch.object(client.logging.loggers, "flush") as mock_log_flush,
    ):
        client.close()
    assert client._closed is True
    assert client._flush_timer is None
    mock_ctx_flush.assert_called_once()
    mock_flag_flush.assert_called_once()
    mock_log_flush.assert_called_once()


def test_async_smpl_client_first_op_starts_periodic_flush_timer():
    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        try:
            assert client._flush_timer is None  # lazy
            client._ensure_started()
            assert client._flush_timer is not None
            assert client._closed is False
        finally:
            await client.close()

    asyncio.run(_run())


def test_async_smpl_client_close_cancels_timer_and_runs_final_flush():
    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        client._ensure_started()
        assert client._flush_timer is not None
        with (
            patch.object(client.platform.contexts, "flush", new=AsyncMock()) as mock_ctx_flush,
            patch.object(client.flags, "flush", new=AsyncMock()) as mock_flag_flush,
            patch.object(client.logging.loggers, "flush", new=AsyncMock()) as mock_log_flush,
        ):
            await client.close()
        assert client._closed is True
        assert client._flush_timer is None
        mock_ctx_flush.assert_awaited_once()
        mock_flag_flush.assert_awaited_once()
        mock_log_flush.assert_awaited_once()

    asyncio.run(_run())


def test_periodic_flush_tick_drains_buffers():
    """Firing the timer's callback drains all three buffers."""
    client = SmplClient(api_key="sk_api_test", environment="test")
    try:
        client._ensure_started()
        timer = client._flush_timer
        assert timer is not None
        timer.cancel()
        with (
            patch.object(client.platform.contexts, "flush") as mock_ctx_flush,
            patch.object(client.flags, "flush") as mock_flag_flush,
            patch.object(client.logging.loggers, "flush") as mock_log_flush,
            patch.object(client, "_schedule_periodic_flush"),
        ):
            timer.function()
        mock_ctx_flush.assert_called_once()
        mock_flag_flush.assert_called_once()
        mock_log_flush.assert_called_once()
    finally:
        client._closed = True
        if client._flush_timer is not None:
            client._flush_timer.cancel()


def test_async_periodic_flush_tick_drains_buffers_via_sync_variants():
    """The async client's tick uses ``flush_sync`` so it can run on a thread."""

    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        try:
            client._ensure_started()
            timer = client._flush_timer
            assert timer is not None
            timer.cancel()
            with (
                patch.object(client.platform.contexts, "flush_sync") as mock_ctx_flush,
                patch.object(client.flags, "flush_sync") as mock_flag_flush,
                patch.object(client.logging.loggers, "flush_sync") as mock_log_flush,
                patch.object(client, "_schedule_periodic_flush"),
            ):
                timer.function()
            mock_ctx_flush.assert_called_once()
            mock_flag_flush.assert_called_once()
            mock_log_flush.assert_called_once()
        finally:
            client._closed = True
            if client._flush_timer is not None:
                client._flush_timer.cancel()
            await client.close()

    asyncio.run(_run())


def test_periodic_flush_tick_no_op_when_closed():
    """If the timer fires after ``close()`` set ``_closed``, the tick is a no-op."""
    client = SmplClient(api_key="sk_api_test", environment="test")
    client._ensure_started()
    timer = client._flush_timer
    assert timer is not None
    timer.cancel()
    client._closed = True
    with (
        patch.object(client.platform.contexts, "flush") as mock_ctx_flush,
        patch.object(client, "_schedule_periodic_flush") as mock_resched,
    ):
        timer.function()
    mock_ctx_flush.assert_not_called()
    mock_resched.assert_not_called()


def test_async_periodic_flush_tick_no_op_when_closed():
    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        client._ensure_started()
        timer = client._flush_timer
        assert timer is not None
        timer.cancel()
        client._closed = True
        with (
            patch.object(client.platform.contexts, "flush_sync") as mock_ctx_flush,
            patch.object(client, "_schedule_periodic_flush") as mock_resched,
        ):
            timer.function()
        mock_ctx_flush.assert_not_called()
        mock_resched.assert_not_called()
        await client.close()

    asyncio.run(_run())


def test_periodic_flush_tick_swallows_flush_errors():
    """A flush exception during the tick logs a warning but doesn't raise."""
    client = SmplClient(api_key="sk_api_test", environment="test")
    client._ensure_started()
    timer = client._flush_timer
    assert timer is not None
    timer.cancel()
    with (
        patch.object(client.platform.contexts, "flush", side_effect=RuntimeError("boom")),
        patch.object(client, "_schedule_periodic_flush") as mock_resched,
    ):
        timer.function()
    # The loop catches and reschedules — verify reschedule still ran.
    mock_resched.assert_called_once()
    client._closed = True
    if client._flush_timer is not None:
        client._flush_timer.cancel()


def test_async_periodic_flush_tick_swallows_flush_errors():
    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        client._ensure_started()
        timer = client._flush_timer
        assert timer is not None
        timer.cancel()
        with (
            patch.object(client.platform.contexts, "flush_sync", side_effect=RuntimeError("boom")),
            patch.object(client.flags, "flush_sync"),
            patch.object(client.logging.loggers, "flush_sync"),
            patch.object(client, "_schedule_periodic_flush") as mock_resched,
        ):
            timer.function()
        mock_resched.assert_called_once()
        client._closed = True
        if client._flush_timer is not None:
            client._flush_timer.cancel()
        await client.close()

    asyncio.run(_run())


def test_final_flush_swallows_errors():
    """``_final_flush`` keeps draining each buffer even if one raises."""
    client = SmplClient(api_key="sk_api_test", environment="test")
    with (
        patch.object(client.platform.contexts, "flush", side_effect=RuntimeError("boom")),
        patch.object(client.flags, "flush") as mock_flag,
        patch.object(client.logging.loggers, "flush") as mock_log,
    ):
        client._final_flush()
    mock_flag.assert_called_once()
    mock_log.assert_called_once()
    client._closed = True
    if client._flush_timer is not None:
        client._flush_timer.cancel()


def test_async_final_flush_swallows_errors():
    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        with (
            patch.object(client.platform.contexts, "flush", new=AsyncMock(side_effect=RuntimeError("boom"))),
            patch.object(client.flags, "flush", new=AsyncMock()) as mock_flag,
            patch.object(client.logging.loggers, "flush", new=AsyncMock()) as mock_log,
        ):
            await client._final_flush()
        mock_flag.assert_awaited_once()
        mock_log.assert_awaited_once()
        client._closed = True
        if client._flush_timer is not None:
            client._flush_timer.cancel()
        with (
            patch.object(client.platform.contexts, "flush", new=AsyncMock()),
            patch.object(client.flags, "flush", new=AsyncMock()),
            patch.object(client.logging.loggers, "flush", new=AsyncMock()),
        ):
            await client.close()

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# flag.get(context=[...]) eagerly registers the explicit context
# ---------------------------------------------------------------------------


def test_flag_get_with_explicit_context_registers():
    """Sync ``flag.get(context=[...])`` queues the explicit context for registration."""
    from smplkit import Context

    client = SmplClient(api_key="sk_api_test", environment="test")
    try:
        client.flags._connected = True  # skip the live install() round-trip
        flag = client.flags.boolean_flag("dark-mode", default=False)
        client.flags._flag_store = {"dark-mode": {"id": "dark-mode", "default": False, "environments": {}}}
        before = client.platform.contexts._buffer.pending_count
        flag.get(context=[Context("user", "explicit-1", plan="pro")])
        assert client.platform.contexts._buffer.pending_count > before
    finally:
        client.close()


def test_async_flag_get_with_explicit_context_registers():
    """Async ``flag.get(context=[...])`` queues the explicit context for registration."""
    from smplkit import Context

    async def _run():
        client = AsyncSmplClient(api_key="sk_api_test", environment="test")
        try:
            client.flags._connected = True
            flag = client.flags.boolean_flag("dark-mode", default=False)
            client.flags._flag_store = {"dark-mode": {"id": "dark-mode", "default": False, "environments": {}}}
            before = client.platform.contexts._buffer.pending_count
            flag.get(context=[Context("user", "explicit-async", plan="pro")])
            assert client.platform.contexts._buffer.pending_count > before
        finally:
            with (
                patch.object(client.platform.contexts, "flush", new=AsyncMock()),
                patch.object(client.flags, "flush", new=AsyncMock()),
                patch.object(client.logging.loggers, "flush", new=AsyncMock()),
            ):
                await client.close()

    asyncio.run(_run())


def test_flag_get_with_set_context_does_not_double_register():
    """When ``set_context`` already registered, ``flag.get()`` reads contextvar without re-registering."""
    from smplkit import Context

    client = SmplClient(api_key="sk_api_test", environment="test")
    try:
        client.flags._connected = True
        flag = client.flags.boolean_flag("dark-mode", default=False)
        client.flags._flag_store = {"dark-mode": {"id": "dark-mode", "default": False, "environments": {}}}
        client.set_context([Context("user", "u-set", plan="free")])
        baseline = client.platform.contexts._buffer.pending_count
        flag.get()
        assert client.platform.contexts._buffer.pending_count == baseline
    finally:
        client.close()


def test_smpl_client_extra_headers_flags() -> None:
    """extra_headers are stored on FlagsClient._flags_http and applied to every request."""
    client = SmplClient(api_key="sk_api_test", environment="test", service="svc", extra_headers={"X-Test": "v"})
    try:
        assert client.flags._flags_http._headers.get("X-Test") == "v"
    finally:
        client.close()


def test_smpl_client_extra_headers_logging() -> None:
    """extra_headers are stored on LoggingClient._logging_http and applied to every request."""
    client = SmplClient(api_key="sk_api_test", environment="test", service="svc", extra_headers={"X-Test": "v"})
    try:
        assert client.logging._logging_http._headers.get("X-Test") == "v"
    finally:
        client.close()


def test_smpl_client_extra_headers_audit() -> None:
    """extra_headers are stored on AuditClient._auth and applied to every request."""
    client = SmplClient(api_key="sk_api_test", environment="test", service="svc", extra_headers={"X-Test": "v"})
    try:
        assert client.audit._auth._headers.get("X-Test") == "v"
    finally:
        client.close()


def test_smpl_client_extra_headers_config() -> None:
    """extra_headers propagate to the config HTTP transport via the management client."""
    client = SmplClient(api_key="sk_api_test", environment="test", service="svc", extra_headers={"X-Test": "v"})
    try:
        assert client._http_client._headers.get("X-Test") == "v"
    finally:
        client.close()


def test_async_smpl_client_extra_headers_audit() -> None:
    """extra_headers propagate through AsyncSmplClient to AsyncAuditClient."""

    async def _run():
        client = AsyncSmplClient(
            api_key="sk_api_test", environment="test", service="svc", extra_headers={"X-Test": "v"}
        )
        try:
            assert client.audit._auth._headers.get("X-Test") == "v"
        finally:
            await client.close()

    asyncio.run(_run())
