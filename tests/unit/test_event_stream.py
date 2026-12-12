# SPDX-License-Identifier: MIT

"""Tests for EventStream — the shared live-event connection to the app gateway."""

import asyncio
import threading
import time
from unittest.mock import MagicMock, patch

import httpx
import pytest

from smplkit._events import (
    _DEFAULT_RETRY_MS,
    _MAX_BACKOFF_MS,
    _READ_TIMEOUT_SECONDS,
    EventStream,
    _SSEParser,
)


@pytest.fixture(autouse=True)
def _no_real_event_stream():
    """Override the conftest no-op patch of ``EventStream.start``.

    This module tests the genuine ``start`` / connect / reconnect machinery
    directly, mocking the network at the httpx-transport boundary per-test.
    It must keep the real ``EventStream.start``, so this no-op override
    shadows the autouse fixture in ``tests/conftest.py``.
    """
    yield


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


class _Body(httpx.AsyncByteStream):
    """Async byte stream body for mocked SSE responses."""

    def __init__(self, chunks: list[bytes], *, hang: bool = False) -> None:
        self._chunks = chunks
        self._hang = hang

    async def __aiter__(self):
        for chunk in self._chunks:
            yield chunk
        if self._hang:
            await asyncio.Event().wait()  # block until cancelled


def _sse_response(chunks, *, status=200, content_type="text/event-stream; charset=utf-8", hang=False):
    return httpx.Response(status, headers={"content-type": content_type}, stream=_Body(chunks, hang=hang))


def _make_stream(handler=None, **kwargs):
    transport = httpx.MockTransport(handler) if handler is not None else None
    kwargs.setdefault("app_base_url", "https://app.smplkit.com")
    kwargs.setdefault("api_key", "sk_test")
    return EventStream(transport=transport, **kwargs)


def _run_connect(stream, handler):
    """Drive one _connect_and_stream call against a mocked transport."""

    async def _go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            await stream._connect_and_stream(http)

    asyncio.run(_go())


# ===================================================================
# 1. SSE parser
# ===================================================================


class TestSSEParser:
    def test_basic_frame(self):
        p = _SSEParser()
        frames = list(p.feed(b'event: flag_changed\ndata: {"id": "x"}\n\n'))
        assert frames == [("flag_changed", '{"id": "x"}')]

    def test_multiple_data_lines_join_with_newline(self):
        p = _SSEParser()
        frames = list(p.feed(b"data: one\ndata: two\n\n"))
        assert frames == [("message", "one\ntwo")]

    def test_missing_event_name_defaults_to_message(self):
        p = _SSEParser()
        frames = list(p.feed(b"data: {}\n\n"))
        assert frames == [("message", "{}")]

    def test_event_name_resets_between_frames(self):
        p = _SSEParser()
        frames = list(p.feed(b"event: flag_changed\ndata: {}\n\ndata: {}\n\n"))
        assert frames == [("flag_changed", "{}"), ("message", "{}")]

    def test_comment_lines_ignored(self):
        p = _SSEParser()
        frames = list(p.feed(b": keepalive\n\nevent: x\ndata: {}\n\n"))
        assert frames == [("x", "{}")]

    def test_empty_data_buffer_not_dispatched(self):
        p = _SSEParser()
        assert list(p.feed(b"event: x\n\n")) == []

    def test_data_field_with_empty_value_not_dispatched(self):
        p = _SSEParser()
        assert list(p.feed(b"data\n\n")) == []

    def test_single_leading_space_stripped_from_value(self):
        p = _SSEParser()
        frames = list(p.feed(b"data:  spaced\n\n"))
        assert frames == [("message", " spaced")]

    def test_value_without_space_after_colon(self):
        p = _SSEParser()
        frames = list(p.feed(b"data:{}\n\n"))
        assert frames == [("message", "{}")]

    def test_retry_field_recorded(self):
        p = _SSEParser()
        assert list(p.feed(b"retry: 250\n\n")) == []
        assert p.retry_ms == 250

    def test_retry_non_digit_ignored(self):
        p = _SSEParser()
        list(p.feed(b"retry: soon\n\n"))
        assert p.retry_ms is None

    def test_unknown_fields_ignored(self):
        p = _SSEParser()
        frames = list(p.feed(b"id: 7\nfuture_field: hi\ndata: {}\n\n"))
        assert frames == [("message", "{}")]

    def test_crlf_terminators(self):
        p = _SSEParser()
        frames = list(p.feed(b"event: x\r\ndata: {}\r\n\r\n"))
        assert frames == [("x", "{}")]

    def test_cr_terminators(self):
        p = _SSEParser()
        frames = list(p.feed(b"event: x\rdata: {}\r\r"))
        assert frames == [("x", "{}")]

    def test_crlf_split_across_chunks(self):
        p = _SSEParser()
        frames = list(p.feed(b"event: x\r"))
        frames += list(p.feed(b"\ndata: {}\r\n\r\n"))
        assert frames == [("x", "{}")]

    def test_chunk_of_only_dangling_lf_after_cr(self):
        p = _SSEParser()
        list(p.feed(b"event: x\r"))
        assert list(p.feed(b"\n")) == []
        frames = list(p.feed(b"data: {}\n\n"))
        assert frames == [("x", "{}")]

    def test_cr_not_followed_by_lf(self):
        p = _SSEParser()
        frames = list(p.feed(b"data: a\r"))
        frames += list(p.feed(b"data: b\r\r"))
        assert frames == [("message", "a\nb")]

    def test_field_value_split_across_chunks(self):
        p = _SSEParser()
        frames = list(p.feed(b"event: flag_ch"))
        frames += list(p.feed(b'anged\ndata: {"id": "k"}\n\n'))
        assert frames == [("flag_changed", '{"id": "k"}')]

    def test_multibyte_utf8_split_across_chunks(self):
        payload = 'data: {"id": "café"}\n\n'.encode()
        # Split in the middle of the two-byte "é" sequence.
        split_at = payload.index("é".encode()) + 1
        p = _SSEParser()
        frames = list(p.feed(payload[:split_at]))
        frames += list(p.feed(payload[split_at:]))
        assert frames == [("message", '{"id": "café"}')]

    def test_leading_bom_stripped(self):
        p = _SSEParser()
        frames = list(p.feed(b"\xef\xbb\xbfevent: x\ndata: {}\n\n"))
        assert frames == [("x", "{}")]

    def test_chunk_of_only_bom(self):
        p = _SSEParser()
        assert list(p.feed(b"\xef\xbb\xbf")) == []
        frames = list(p.feed(b"data: {}\n\n"))
        assert frames == [("message", "{}")]

    def test_bom_only_stripped_when_present(self):
        p = _SSEParser()
        frames = list(p.feed(b"data: {}\n\n"))
        assert frames == [("message", "{}")]

    def test_empty_chunk_is_noop(self):
        p = _SSEParser()
        assert list(p.feed(b"")) == []

    def test_incomplete_line_buffers_until_terminator(self):
        p = _SSEParser()
        assert list(p.feed(b"data: {}")) == []
        frames = list(p.feed(b"\n\n"))
        assert frames == [("message", "{}")]


# ===================================================================
# 2. Listener registration and dispatch
# ===================================================================


class TestListenerRegistration:
    def test_on_registers_listener(self):
        stream = _make_stream()
        cb = MagicMock()
        stream.on("config_changed", cb)

        stream._dispatch("config_changed", {"id": "abc"})
        cb.assert_called_once_with({"id": "abc"})

    def test_multiple_listeners_for_same_event(self):
        stream = _make_stream()
        cb1 = MagicMock()
        cb2 = MagicMock()
        stream.on("config_changed", cb1)
        stream.on("config_changed", cb2)

        stream._dispatch("config_changed", {"id": "abc"})
        cb1.assert_called_once()
        cb2.assert_called_once()

    def test_different_events_dispatch_independently(self):
        stream = _make_stream()
        config_cb = MagicMock()
        flag_cb = MagicMock()
        stream.on("config_changed", config_cb)
        stream.on("flag_changed", flag_cb)

        stream._dispatch("config_changed", {"id": "abc"})
        config_cb.assert_called_once()
        flag_cb.assert_not_called()

        stream._dispatch("flag_changed", {"id": "my-flag"})
        flag_cb.assert_called_once()

    def test_off_removes_listener(self):
        stream = _make_stream()
        cb = MagicMock()
        stream.on("config_changed", cb)
        stream.off("config_changed", cb)

        stream._dispatch("config_changed", {"id": "abc"})
        cb.assert_not_called()

    def test_off_nonexistent_listener_is_noop(self):
        stream = _make_stream()
        cb = MagicMock()
        stream.off("config_changed", cb)  # Should not raise

    def test_listener_exception_is_caught(self):
        stream = _make_stream()
        bad_cb = MagicMock(side_effect=ValueError("boom"))
        good_cb = MagicMock()
        stream.on("config_changed", bad_cb)
        stream.on("config_changed", good_cb)

        stream._dispatch("config_changed", {"id": "abc"})
        bad_cb.assert_called_once()
        good_cb.assert_called_once()

    def test_unmatched_event_does_not_call_any_callback(self):
        stream = _make_stream()
        cb = MagicMock()
        stream.on("flag_changed", cb)

        stream._dispatch("logger_updated", {"id": "abc"})  # not registered
        cb.assert_not_called()


class TestRefetchRegistration:
    def test_on_refetch_registers_callback(self):
        stream = _make_stream()
        cb = MagicMock()
        stream.on_refetch(cb)
        stream._run_refetch_callbacks()
        cb.assert_called_once_with()

    def test_off_refetch_removes_callback(self):
        stream = _make_stream()
        cb = MagicMock()
        stream.on_refetch(cb)
        stream.off_refetch(cb)
        stream._run_refetch_callbacks()
        cb.assert_not_called()

    def test_off_refetch_nonexistent_is_noop(self):
        stream = _make_stream()
        stream.off_refetch(MagicMock())  # Should not raise

    def test_refetch_exception_is_caught(self):
        stream = _make_stream()
        bad = MagicMock(side_effect=ValueError("boom"))
        good = MagicMock()
        stream.on_refetch(bad)
        stream.on_refetch(good)
        stream._run_refetch_callbacks()
        bad.assert_called_once()
        good.assert_called_once()


# ===================================================================
# 3. Connection status + URL construction
# ===================================================================


class TestConnectionStatus:
    def test_initial_status(self):
        stream = _make_stream()
        assert stream.connection_status == "disconnected"


class TestBuildEventsUrl:
    def test_https_base(self):
        stream = _make_stream(app_base_url="https://app.smplkit.com")
        assert stream._build_events_url() == "https://app.smplkit.com/api/v1/events"

    def test_http_base_preserved(self):
        stream = _make_stream(app_base_url="http://localhost:8080")
        assert stream._build_events_url() == "http://localhost:8080/api/v1/events"

    def test_trailing_slash_stripped(self):
        stream = _make_stream(app_base_url="https://app.smplkit.com/")
        assert stream._build_events_url() == "https://app.smplkit.com/api/v1/events"

    def test_bare_url_gets_https_prefix(self):
        stream = _make_stream(app_base_url="app.smplkit.com")
        assert stream._build_events_url() == "https://app.smplkit.com/api/v1/events"


# ===================================================================
# 4. Backoff schedule
# ===================================================================


class TestBackoff:
    def test_constants(self):
        assert _DEFAULT_RETRY_MS == 1000
        assert _MAX_BACKOFF_MS == 60_000
        assert _READ_TIMEOUT_SECONDS == 45.0

    def test_doubles_and_caps_at_60s(self):
        stream = _make_stream()
        delays = [stream._next_backoff_delay() for _ in range(8)]
        assert delays == [1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 60.0, 60.0]

    def test_seeded_from_server_retry_value(self):
        stream = _make_stream()
        stream._retry_ms = 250
        assert stream._next_backoff_delay() == 0.25
        assert stream._next_backoff_delay() == 0.5


# ===================================================================
# 5. Connect flow
# ===================================================================


class TestConnectAndStream:
    def test_success_sets_connected_and_dispatches(self):
        received = []
        stream = _make_stream()
        stream.on("flag_changed", received.append)
        chunks = [b"event: connected\ndata: {}\n\n", b'event: flag_changed\ndata: {"id": "k"}\n\n']

        _run_connect(stream, lambda request: _sse_response(chunks))
        assert stream.connection_status == "connected"
        assert received == [{"id": "k"}]

    def test_sends_sse_headers_and_no_query_credentials(self):
        seen = {}

        def handler(request):
            seen["url"] = str(request.url)
            seen["accept"] = request.headers["accept"]
            seen["authorization"] = request.headers["authorization"]
            return _sse_response([])

        stream = _make_stream()
        _run_connect(stream, handler)
        assert seen["url"] == "https://app.smplkit.com/api/v1/events"
        assert seen["accept"] == "text/event-stream"
        assert seen["authorization"] == "Bearer sk_test"

    def test_non_200_raises(self):
        stream = _make_stream()
        with pytest.raises(RuntimeError, match="HTTP 401"):
            _run_connect(stream, lambda request: httpx.Response(401))

    def test_wrong_content_type_raises(self):
        stream = _make_stream()
        with pytest.raises(RuntimeError, match="content type"):
            _run_connect(stream, lambda request: _sse_response([], content_type="application/json"))

    def test_retry_value_updates_backoff_base(self):
        stream = _make_stream()
        _run_connect(stream, lambda request: _sse_response([b"retry: 500\n\n"]))
        assert stream._retry_ms == 500

    def test_closed_mid_stream_stops_reading(self):
        stream = _make_stream()
        received = []

        def close_after_first(data):
            received.append(data)
            stream._closed = True

        stream.on("connected", close_after_first)
        chunks = [b"event: connected\ndata: {}\n\n", b'event: flag_changed\ndata: {"id": "k"}\n\n']
        _run_connect(stream, lambda request: _sse_response(chunks))
        assert received == [{}]

    def test_successful_connect_resets_backoff_attempt(self):
        stream = _make_stream()
        stream._attempt = 5
        _run_connect(stream, lambda request: _sse_response([]))
        assert stream._attempt == 0

    def test_refetch_not_run_on_initial_connect(self):
        stream = _make_stream()
        refetch = MagicMock()
        stream.on_refetch(refetch)
        _run_connect(stream, lambda request: _sse_response([]))
        refetch.assert_not_called()

    def test_connect_records_gauge(self):
        metrics = MagicMock()
        stream = _make_stream(metrics=metrics)
        _run_connect(stream, lambda request: _sse_response([]))
        metrics.record_gauge.assert_called_once_with("platform.event_connections", 1, unit="connections")


class TestHandleFrame:
    def test_valid_json_object_dispatched(self):
        stream = _make_stream()
        cb = MagicMock()
        stream.on("flag_changed", cb)
        stream._handle_frame("flag_changed", '{"id": "k"}')
        cb.assert_called_once_with({"id": "k"})

    def test_non_json_data_ignored(self):
        stream = _make_stream()
        cb = MagicMock()
        stream.on("flag_changed", cb)
        stream._handle_frame("flag_changed", "not json")
        cb.assert_not_called()

    def test_non_object_payload_ignored(self):
        stream = _make_stream()
        cb = MagicMock()
        stream.on("flag_changed", cb)
        stream._handle_frame("flag_changed", "[1, 2]")
        cb.assert_not_called()


# ===================================================================
# 6. Reconnect loop (backoff + refetch)
# ===================================================================


class TestReconnectLoop:
    def test_backoff_resets_after_successful_connect(self):
        """REQUIRED: the delay sequence returns to base after a successful connect."""
        connects = []

        def handler(request):
            n = len(connects)
            connects.append(n)
            if n == 2:
                # Third attempt succeeds; its stream ends immediately.
                return _sse_response([b"event: connected\ndata: {}\n\n"])
            return httpx.Response(500)

        stream = _make_stream(handler)
        delays = []
        real_sleep = asyncio.sleep

        async def fake_sleep(delay):
            delays.append(delay)
            if len(delays) >= 4:
                stream._closed = True
            await real_sleep(0)

        with patch("smplkit._events.asyncio.sleep", fake_sleep):
            asyncio.run(stream._main())

        # fail (1s), fail (2s), success -> reset, drop (1s), fail (2s)
        assert delays == [1.0, 2.0, 1.0, 2.0]

    def test_reconnect_triggers_full_refetch(self):
        """REQUIRED: refetch callbacks run on reconnect, not on the initial connect."""
        connects = []

        def handler(request):
            connects.append(1)
            return _sse_response([b"event: connected\ndata: {}\n\n"])

        stream = _make_stream(handler)
        refetch_at = []

        def refetch():
            refetch_at.append(len(connects))
            stream._closed = True

        stream.on_refetch(refetch)
        real_sleep = asyncio.sleep

        async def fake_sleep(delay):
            await real_sleep(0)

        with patch("smplkit._events.asyncio.sleep", fake_sleep):
            asyncio.run(stream._main())

        # Ran exactly once, during the second (re)connect — never the first.
        assert refetch_at == [2]

    def test_connection_drop_records_gauge_zero(self):
        metrics = MagicMock()

        def handler(request):
            return _sse_response([b"event: connected\ndata: {}\n\n"])

        stream = _make_stream(handler, metrics=metrics)
        real_sleep = asyncio.sleep

        async def fake_sleep(delay):
            stream._closed = True
            await real_sleep(0)

        with patch("smplkit._events.asyncio.sleep", fake_sleep):
            asyncio.run(stream._main())

        metrics.record_gauge.assert_any_call("platform.event_connections", 0, unit="connections")

    def test_failed_connect_does_not_record_gauge(self):
        metrics = MagicMock()
        stream = _make_stream(lambda request: httpx.Response(500), metrics=metrics)
        real_sleep = asyncio.sleep

        async def fake_sleep(delay):
            stream._closed = True
            await real_sleep(0)

        with patch("smplkit._events.asyncio.sleep", fake_sleep):
            asyncio.run(stream._main())

        metrics.record_gauge.assert_not_called()
        assert stream.connection_status == "reconnecting"

    def test_retry_seed_applies_to_next_delay(self):
        connects = []

        def handler(request):
            n = len(connects)
            connects.append(n)
            if n == 0:
                # Server seeds retry before the stream ends.
                return _sse_response([b"retry: 40\n\nevent: connected\ndata: {}\n\n"])
            return httpx.Response(500)

        stream = _make_stream(handler)
        delays = []
        real_sleep = asyncio.sleep

        async def fake_sleep(delay):
            delays.append(delay)
            if len(delays) >= 2:
                stream._closed = True
            await real_sleep(0)

        with patch("smplkit._events.asyncio.sleep", fake_sleep):
            asyncio.run(stream._main())

        assert delays == [0.04, 0.08]

    def test_closed_during_stream_breaks_without_sleeping(self):
        stream = _make_stream(lambda request: _sse_response([b"event: connected\ndata: {}\n\n"]))
        stream.on("connected", lambda data: setattr(stream, "_closed", True))
        sleep_calls = []
        real_sleep = asyncio.sleep

        async def fake_sleep(delay):
            sleep_calls.append(delay)
            await real_sleep(0)

        with patch("smplkit._events.asyncio.sleep", fake_sleep):
            asyncio.run(stream._main())

        assert sleep_calls == []

    def test_closed_before_main_never_connects(self):
        connects = []

        def handler(request):
            connects.append(1)
            return _sse_response([])

        stream = _make_stream(handler)
        stream._closed = True
        asyncio.run(stream._main())
        assert connects == []

    def test_cancellation_propagates(self):
        stream = _make_stream(lambda request: _sse_response([], hang=True))

        async def _go():
            task = asyncio.ensure_future(stream._main())
            await asyncio.sleep(0.05)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

        asyncio.run(_go())

    def test_main_uses_45s_read_timeout(self, monkeypatch):
        captured = {}
        real_client = httpx.AsyncClient

        class CapturingClient(real_client):
            def __init__(self, **kwargs):
                captured.update(kwargs)
                super().__init__(**kwargs)

        monkeypatch.setattr("smplkit._events.httpx.AsyncClient", CapturingClient)
        stream = _make_stream()
        stream._closed = True
        asyncio.run(stream._main())
        assert captured["timeout"].read == _READ_TIMEOUT_SECONDS


# ===================================================================
# 7. Thread entry
# ===================================================================


class TestThreadEntry:
    def test_creates_event_loop(self):
        stream = _make_stream()
        stream._closed = True
        stream._thread_entry()
        assert stream._loop is not None
        assert stream._loop.is_closed()

    def test_exception_in_main_is_caught(self):
        stream = _make_stream()

        async def boom():
            raise RuntimeError("boom")

        stream._main = boom
        stream._thread_entry()
        assert stream._loop is not None
        assert stream._loop.is_closed()

    def test_cancelled_main_is_clean(self):
        stream = _make_stream()

        async def cancels():
            raise asyncio.CancelledError()

        stream._main = cancels
        stream._thread_entry()  # Should not raise
        assert stream._loop is not None
        assert stream._loop.is_closed()

    def test_cancels_pending_tasks(self):
        stream = _make_stream()

        async def _main_with_pending():
            async def _lingering():
                await asyncio.sleep(999)

            asyncio.ensure_future(_lingering())  # noqa: RUF006 — deliberately unreferenced: the test verifies pending tasks get cancelled
            # Return immediately — the lingering task stays pending
            return

        stream._main = _main_with_pending
        stream._thread_entry()
        assert stream._loop is not None
        assert stream._loop.is_closed()


# ===================================================================
# 8. Lifecycle (start / stop)
# ===================================================================


class TestLifecycle:
    def test_start_creates_daemon_thread(self):
        stream = _make_stream()
        with patch.object(stream, "_thread_entry"):
            stream.start()

        assert stream._thread is not None
        assert isinstance(stream._thread, threading.Thread)
        assert stream._thread.daemon is True
        assert stream._thread.name == "smplkit-events"
        stream._thread.join(timeout=2.0)

    def test_stop_sets_closed(self):
        stream = _make_stream()
        stream.stop()
        assert stream._closed is True
        assert stream.connection_status == "disconnected"

    def test_stop_joins_thread(self):
        stream = _make_stream()
        mock_thread = MagicMock()
        mock_thread.is_alive.return_value = True
        stream._thread = mock_thread

        stream.stop()
        mock_thread.join.assert_called_once_with(timeout=2.0)

    def test_stop_with_closed_loop_swallows_runtime_error(self):
        stream = _make_stream()
        loop = asyncio.new_event_loop()
        loop.close()
        stream._loop = loop
        stream._main_task = MagicMock()
        stream.stop()  # Should not raise

    def test_start_stream_stop_full_lifecycle(self):
        """End-to-end: start() connects on a daemon thread; stop() tears down."""
        stream = _make_stream(lambda request: _sse_response([b"event: connected\ndata: {}\n\n"], hang=True))
        stream.start()
        deadline = time.monotonic() + 5.0
        while stream.connection_status != "connected":
            assert time.monotonic() < deadline, "stream never connected"
            time.sleep(0.01)

        stream.stop()
        assert stream.connection_status == "disconnected"
        assert stream._thread is not None
        assert not stream._thread.is_alive()


# ===================================================================
# 9. Multi-product event routing
# ===================================================================


class TestMultiProductRouting:
    def test_config_and_flags_receive_their_own_events(self):
        """Config and flags listeners receive only their own events."""
        stream = _make_stream()

        config_events = []
        flag_events = []

        stream.on("config_changed", config_events.append)
        stream.on("flag_changed", flag_events.append)

        stream._dispatch("config_changed", {"id": "cfg-001"})
        stream._dispatch("flag_changed", {"id": "my-flag"})

        assert config_events == [{"id": "cfg-001"}]
        assert flag_events == [{"id": "my-flag"}]

    def test_multiple_config_listeners(self):
        """Multiple config runtimes can listen for config_changed."""
        stream = _make_stream()

        rt1_events = []
        rt2_events = []

        stream.on("config_changed", rt1_events.append)
        stream.on("config_changed", rt2_events.append)

        stream._dispatch("config_changed", {"id": "cfg-001"})

        assert len(rt1_events) == 1
        assert len(rt2_events) == 1

    def test_full_wire_sequence_dispatches_and_ignores_unknowns(self):
        """A realistic frame sequence: names route, unknowns and comments no-op."""
        stream = _make_stream()
        seen = []
        stream.on("flag_changed", lambda d: seen.append(("flag_changed", d)))
        stream.on("configs_changed", lambda d: seen.append(("configs_changed", d)))
        chunks = [
            b"retry: 1000\n\n",
            b"event: connected\ndata: {}\n\n",
            b'event: flag_changed\ndata: {"id": "checkout-v2"}\n\n',
            b": keepalive\n",
            b"event: something_new\ndata: {}\n\n",
            b"event: configs_changed\ndata: {}\n\n",
        ]
        _run_connect(stream, lambda request: _sse_response(chunks))
        assert seen == [
            ("flag_changed", {"id": "checkout-v2"}),
            ("configs_changed", {}),
        ]
        assert stream._retry_ms == 1000


# ===================================================================
# 10. Lazy initialization from client
# ===================================================================


class TestLazyInit:
    def test_events_manager_none_until_ensure_events(self):
        from smplkit.clients import SmplClient

        client = SmplClient(api_key="sk_test", environment="test")
        assert client._events_manager is None

    def test_ensure_events_creates_and_starts(self):
        from smplkit.clients import SmplClient

        client = SmplClient(api_key="sk_test", environment="test")
        with patch.object(EventStream, "start"):
            stream = client._ensure_events()
            assert stream is not None
            assert client._events_manager is stream
            stream.start.assert_called_once()

    def test_ensure_events_reuses_existing(self):
        from smplkit.clients import SmplClient

        client = SmplClient(api_key="sk_test", environment="test")
        with patch.object(EventStream, "start"):
            stream1 = client._ensure_events()
            stream2 = client._ensure_events()
            assert stream1 is stream2

    def test_close_stops_events_manager(self):
        from smplkit.clients import SmplClient

        client = SmplClient(api_key="sk_test", environment="test")
        with patch.object(EventStream, "start"):
            stream = client._ensure_events()
        with patch.object(stream, "stop"):
            client.close()
            stream.stop.assert_called_once()
        assert client._events_manager is None

    def test_close_without_events_is_fine(self):
        from smplkit.clients import SmplClient

        client = SmplClient(api_key="sk_test", environment="test")
        client.close()  # Should not raise


# ===================================================================
# 11. Read-only channel
# ===================================================================


class TestReadOnlyChannel:
    def test_connect_issues_a_single_get_and_sends_no_body(self):
        """The stream is strictly read-only: one GET, no request body."""
        requests = []

        def handler(request):
            requests.append(request)
            return _sse_response([b"event: connected\ndata: {}\n\n"])

        stream = _make_stream()
        _run_connect(stream, handler)
        assert len(requests) == 1
        assert requests[0].method == "GET"
        assert requests[0].read() == b""
