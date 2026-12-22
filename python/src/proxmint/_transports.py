"""The rotating transports, written once for httpx and HTTPX2: both have the same transport API."""

from __future__ import annotations

from . import _Pool


def make(lib, module: str):
    """The sync and async transport classes built on `lib` (httpx or httpx2), named as part of `module`."""

    class RotatingTransport(lib.BaseTransport):
        """Sends each request through the next proxy in a pool. When a proxy fails, it
        is dropped and the request is retried through another, up to `tries` proxies.

            client = Client(transport=RotatingTransport())

        proxies: your own proxy URLs, credentials included if they need them (socks5://
        needs the library's `socks` extra). Without them the pool is the Proxmint free list, filtered
        by `filters` (see `proxmint.free_proxies`; protocol defaults to "http") and
        fetched again whenever it runs dry.
        """

        def __init__(self, proxies=None, *, tries: int = 3, **filters):
            self._pool = _Pool(proxies, filters)
            self._tries = tries
            self._transports: dict[str, lib.HTTPTransport] = {}

        def handle_request(self, request: lib.Request) -> lib.Response:
            for attempt in range(1, self._tries + 1):
                proxy = self._pool.take()
                transport = self._transports.get(proxy) or self._transports.setdefault(proxy, lib.HTTPTransport(proxy=proxy))
                try:
                    response = transport.handle_request(request)
                except lib.TransportError:
                    self._drop(proxy)
                    if attempt == self._tries:
                        raise
                    continue
                if response.status_code != 407 or attempt == self._tries:
                    return response
                response.close()  # the proxy wants credentials it was not given
                self._drop(proxy)
            raise AssertionError("unreachable")

        def _drop(self, proxy: str) -> None:
            self._pool.drop(proxy)
            if (transport := self._transports.pop(proxy, None)) is not None:
                transport.close()

        def close(self) -> None:
            for transport in self._transports.values():
                transport.close()
            self._transports.clear()

    class AsyncRotatingTransport(lib.AsyncBaseTransport):
        """`RotatingTransport` for `AsyncClient`."""

        def __init__(self, proxies=None, *, tries: int = 3, **filters):
            self._pool = _Pool(proxies, filters)
            self._tries = tries
            self._transports: dict[str, lib.AsyncHTTPTransport] = {}

        async def handle_async_request(self, request: lib.Request) -> lib.Response:
            for attempt in range(1, self._tries + 1):
                proxy = await self._pool.take_async()
                transport = self._transports.get(proxy) or self._transports.setdefault(proxy, lib.AsyncHTTPTransport(proxy=proxy))
                try:
                    response = await transport.handle_async_request(request)
                except lib.TransportError:
                    await self._drop(proxy)
                    if attempt == self._tries:
                        raise
                    continue
                if response.status_code != 407 or attempt == self._tries:
                    return response
                await response.aclose()
                await self._drop(proxy)
            raise AssertionError("unreachable")

        async def _drop(self, proxy: str) -> None:
            self._pool.drop(proxy)
            if (transport := self._transports.pop(proxy, None)) is not None:
                await transport.aclose()

        async def aclose(self) -> None:
            for transport in self._transports.values():
                await transport.aclose()
            self._transports.clear()

    for cls in (RotatingTransport, AsyncRotatingTransport):
        cls.__module__, cls.__qualname__ = module, cls.__name__
    return RotatingTransport, AsyncRotatingTransport
