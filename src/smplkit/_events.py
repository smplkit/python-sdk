# SPDX-License-Identifier: MIT

"""Shared live-event stream from the app service event gateway.

A single :class:`EventStream` instance is shared across all product
modules (config, flags, logging) within one :class:`SmplClient`.  Product
modules register listeners for specific event names; the shared stream
dispatches incoming events to the appropriate listeners.

Transport: Server-Sent Events (SSE) over plain HTTPS via httpx streaming.
The channel is strictly read-only — after the request itself the client
never sends anything.
"""

from __future__ import annotations

import asyncio
import codecs
import json
import logging
import threading
import traceback
from collections import defaultdict
from collections.abc import Callable, Iterator
from typing import Any

import httpx

from smplkit._debug import debug
from smplkit._transport import SDK_USER_AGENT

logger = logging.getLogger("smplkit.events")

# Reconnect backoff base until the server supplies a ``retry:`` value (ms).
_DEFAULT_RETRY_MS = 1000
# Reconnect backoff ceiling (ms).
_MAX_BACKOFF_MS = 60_000
# Liveness: the server emits a keepalive comment every 30 seconds when idle;
# two missed keepalives (45s without a single byte) means the connection is
# dead and the stream reconnects.  Any received bytes — including comment
# frames — reset the read timer (httpx read timeouts are per-read).
_READ_TIMEOUT_SECONDS = 45.0
_CONNECT_TIMEOUT_SECONDS = 10.0


class _SSEParser:
    """Incremental parser for a Server-Sent Events byte stream.

    Feed raw byte chunks as they arrive; :meth:`feed` yields
    ``(event_name, data)`` tuples for each complete frame.  Implements the
    SSE wire grammar:

    - UTF-8 decoding (multi-byte sequences may split across chunks)
    - ``\\n``, ``\\r\\n``, and ``\\r`` line terminators
    - a single leading BOM is stripped
    - field values split across read-buffer boundaries
    - lines beginning with ``:`` are comments
    - multiple ``data:`` lines join with ``\\n``
    - unknown fields are ignored
    - ``retry:`` values (ASCII digits only) are recorded on :attr:`retry_ms`

    ``id:`` fields are deliberately ignored — resume is not supported and
    the client never sends ``Last-Event-ID``.
    """

    def __init__(self) -> None:
        self._decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self._buffer = ""
        self._bom_pending = True
        self._prev_cr = False
        self._event_name = ""
        self._data_lines: list[str] = []
        self.retry_ms: int | None = None

    def feed(self, chunk: bytes) -> Iterator[tuple[str, str]]:
        """Consume *chunk*; yield ``(event_name, data)`` per complete frame."""
        text = self._decoder.decode(chunk)
        if not text:
            return
        if self._bom_pending:
            self._bom_pending = False
            if text.startswith("\ufeff"):
                text = text[1:]
                if not text:
                    return
        # A ``\r\n`` pair split across chunks: the ``\r`` already terminated
        # the line in the previous chunk, so drop the dangling ``\n``.
        if self._prev_cr and text.startswith("\n"):
            text = text[1:]
            if not text:
                return
        self._prev_cr = text.endswith("\r")
        # Normalize all three terminators to ``\n`` (safe now that a
        # split ``\r\n`` pair has been handled above).
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        self._buffer += text
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            frame = self._process_line(line)
            if frame is not None:
                yield frame

    def _process_line(self, line: str) -> tuple[str, str] | None:
        """Process one complete line; return a frame on a dispatching blank line."""
        if not line:
            return self._take_frame()
        if line.startswith(":"):
            return None  # comment (keepalive)
        name, sep, value = line.partition(":")
        if sep and value.startswith(" "):
            value = value[1:]
        if name == "event":
            self._event_name = value
        elif name == "data":
            self._data_lines.append(value)
        elif name == "retry" and value.isascii() and value.isdigit():
            self.retry_ms = int(value)
        # ``id:`` and unknown fields are ignored silently.
        return None

    def _take_frame(self) -> tuple[str, str] | None:
        """Return the accumulated frame (and reset), or ``None`` if empty."""
        event_name = self._event_name
        data = "\n".join(self._data_lines)
        self._event_name = ""
        self._data_lines = []
        if not data:
            return None  # empty data buffer: nothing to dispatch
        return (event_name or "message", data)


class EventStream:
    """Manages a single live-event connection to the app service gateway.

    The app service gateway contract:

    - ``GET {app_base_url}/api/v1/events`` with ``Accept: text/event-stream``
      and ``Authorization: Bearer {api_key}``
    - A successful connect is an HTTP 200 with a ``text/event-stream``
      content type; auth failure is a plain HTTP 401
    - The server pushes frames — ``event:`` carries the event name,
      ``data:`` carries the JSON payload (``{"id": "<key>"}`` for
      single-resource events, ``{}`` otherwise) — plus comment keepalives
    - No subscribe message — the API key determines the account

    Reconnects use exponential backoff seeded from the server's ``retry:``
    value (default 1000 ms), doubling, capped at 60 s, and reset to base on
    every successful connect.  On every successful *re*connect (not the
    initial connect) the registered refetch callbacks run so each loaded
    product module can recover changes missed while disconnected.
    """

    def __init__(
        self,
        *,
        app_base_url: str,
        api_key: str,
        metrics: Any = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._app_base_url = app_base_url
        self._api_key = api_key
        self._metrics = metrics
        self._transport = transport  # test seam: httpx transport override

        self._listeners: dict[str, list[Callable[[dict[str, Any]], None]]] = defaultdict(list)
        self._refetch_callbacks: list[Callable[[], None]] = []
        self._listeners_lock = threading.Lock()

        self._connection_status: str = "disconnected"
        self._closed = False
        self._retry_ms = _DEFAULT_RETRY_MS
        self._attempt = 0
        self._connected_once = False
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._main_task: asyncio.Task[None] | None = None

    # ------------------------------------------------------------------
    # Listener registration
    # ------------------------------------------------------------------

    def on(self, event_name: str, callback: Callable[[dict[str, Any]], None]) -> None:
        """Register a listener for a specific event name."""
        with self._listeners_lock:
            self._listeners[event_name].append(callback)

    def off(self, event_name: str, callback: Callable[[dict[str, Any]], None]) -> None:
        """Unregister a listener for a specific event name."""
        with self._listeners_lock:
            try:
                self._listeners[event_name].remove(callback)
            except ValueError:
                pass

    def on_refetch(self, callback: Callable[[], None]) -> None:
        """Register a full-refetch callback to run after every reconnect.

        Each loaded product module registers its bulk-refresh path here so a
        successful *re*connect (never the initial connect) recovers any
        changes missed while the stream was down.
        """
        with self._listeners_lock:
            self._refetch_callbacks.append(callback)

    def off_refetch(self, callback: Callable[[], None]) -> None:
        """Unregister a refetch callback."""
        with self._listeners_lock:
            try:
                self._refetch_callbacks.remove(callback)
            except ValueError:
                pass

    def _dispatch(self, event_name: str, data: dict[str, Any]) -> None:
        """Dispatch an event to all registered listeners."""
        with self._listeners_lock:
            callbacks = list(self._listeners.get(event_name, []))
        if not callbacks:
            debug("events", f"no handler registered for event: {event_name!r}")
            return
        debug("events", f"routing {event_name!r} to {len(callbacks)} handler(s)")
        for cb in callbacks:
            try:
                cb(data)
            except Exception:
                logger.error("Exception in event listener for %r", event_name, exc_info=True)

    def _run_refetch_callbacks(self) -> None:
        """Run every registered refetch callback (reconnect staleness guard)."""
        with self._listeners_lock:
            callbacks = list(self._refetch_callbacks)
        debug("events", f"reconnected — running {len(callbacks)} refetch callback(s)")
        for cb in callbacks:
            try:
                cb()
            except Exception:
                logger.error("Exception in refetch callback after reconnect", exc_info=True)

    # ------------------------------------------------------------------
    # Connection status
    # ------------------------------------------------------------------

    @property
    def connection_status(self) -> str:
        """Return the current connection status."""
        return self._connection_status

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start the background event-stream thread."""
        debug("events", "starting shared event-stream background thread")
        self._closed = False
        thread = threading.Thread(
            target=self._thread_entry,
            name="smplkit-events",
            daemon=True,
        )
        self._thread = thread
        thread.start()

    def stop(self) -> None:
        """Stop the event stream and background thread."""
        debug("events", "stopping shared event stream")
        self._closed = True
        self._connection_status = "disconnected"

        loop = self._loop
        task = self._main_task
        if loop is not None and task is not None:
            try:
                loop.call_soon_threadsafe(task.cancel)
            except RuntimeError:
                pass  # loop already closed

        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    # ------------------------------------------------------------------
    # Background thread
    # ------------------------------------------------------------------

    def _thread_entry(self) -> None:
        """Entry point for the event-stream background thread."""
        loop = asyncio.new_event_loop()
        self._loop = loop
        try:
            self._main_task = loop.create_task(self._main())
            loop.run_until_complete(self._main_task)
        except asyncio.CancelledError:
            pass  # stop() cancelled the main task — clean shutdown
        except Exception:
            logger.error("Shared event-stream thread exited unexpectedly", exc_info=True)
        finally:
            pending = asyncio.all_tasks(loop)
            for task in pending:
                task.cancel()
            if pending:
                loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            loop.close()

    # ------------------------------------------------------------------
    # URL construction
    # ------------------------------------------------------------------

    def _build_events_url(self) -> str:
        """Construct the event-stream URL from the app base URL."""
        url = self._app_base_url
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        return url.rstrip("/") + "/api/v1/events"

    # ------------------------------------------------------------------
    # Connect / receive / reconnect
    # ------------------------------------------------------------------

    async def _main(self) -> None:
        """Main async routine: connect-and-stream with backoff, forever."""
        timeout = httpx.Timeout(_CONNECT_TIMEOUT_SECONDS, read=_READ_TIMEOUT_SECONDS)
        async with httpx.AsyncClient(timeout=timeout, transport=self._transport) as http:
            while not self._closed:
                try:
                    await self._connect_and_stream(http)
                    disconnect_reason = "stream ended"
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    disconnect_reason = repr(exc)
                    debug("events", traceback.format_exc().strip())
                if self._closed:
                    break
                if self._connection_status == "connected":
                    # An established connection dropped.
                    if self._metrics is not None:
                        self._metrics.record_gauge("platform.event_connections", 0, unit="connections")
                    logger.warning("Shared event stream disconnected (%s), reconnecting...", disconnect_reason)
                else:
                    logger.warning("Shared event stream connection attempt failed (%s), will retry.", disconnect_reason)
                self._connection_status = "reconnecting"
                delay = self._next_backoff_delay()
                debug("events", f"reconnecting in {delay:.3f}s (attempt {self._attempt})")
                await asyncio.sleep(delay)

    def _next_backoff_delay(self) -> float:
        """Return the next reconnect delay in seconds; advances the attempt."""
        delay_ms = min(self._retry_ms * (2**self._attempt), _MAX_BACKOFF_MS)
        self._attempt += 1
        return delay_ms / 1000.0

    async def _connect_and_stream(self, http: httpx.AsyncClient) -> None:
        """Open the event stream and process frames until it ends or errors."""
        url = self._build_events_url()
        self._connection_status = "connecting"
        debug("events", f"connecting to {url}")
        headers = {
            "Accept": "text/event-stream",
            "Authorization": f"Bearer {self._api_key}",
            # CloudFront's WAF blocks requests that omit a User-Agent header;
            # send the same SDK-identifying value the HTTP transports use.
            "User-Agent": SDK_USER_AGENT,
        }
        async with http.stream("GET", url, headers=headers) as response:
            if response.status_code != 200:
                raise RuntimeError(f"event stream connect failed: HTTP {response.status_code}")
            content_type = response.headers.get("content-type", "")
            if "text/event-stream" not in content_type.lower():
                raise RuntimeError(f"event stream connect failed: unexpected content type {content_type!r}")

            was_reconnect = self._connected_once
            self._connected_once = True
            self._attempt = 0  # successful connect resets backoff to base
            self._connection_status = "connected"
            debug("events", f"connected to {url}")
            if self._metrics is not None:
                self._metrics.record_gauge("platform.event_connections", 1, unit="connections")
            if was_reconnect:
                self._run_refetch_callbacks()

            parser = _SSEParser()
            async for chunk in response.aiter_bytes():
                if self._closed:
                    return
                for event_name, data in parser.feed(chunk):
                    self._handle_frame(event_name, data)
                if parser.retry_ms is not None:
                    self._retry_ms = parser.retry_ms

    def _handle_frame(self, event_name: str, data: str) -> None:
        """Decode one frame's JSON payload and dispatch it."""
        debug("events", f"event received: {event_name!r} data={data!r}")
        try:
            payload = json.loads(data)
        except ValueError:
            debug("events", f"ignoring frame with non-JSON data: {data!r}")
            return
        if not isinstance(payload, dict):
            debug("events", f"ignoring frame with non-object payload: {payload!r}")
            return
        self._dispatch(event_name, payload)
