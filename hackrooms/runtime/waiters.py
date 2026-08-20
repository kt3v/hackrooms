from __future__ import annotations

import asyncio
from collections import defaultdict


class WaiterHub:
    def __init__(self) -> None:
        self._by_room: dict[str, list[asyncio.Future]] = defaultdict(list)

    def wake(self, code: str) -> None:
        waiters = self._by_room.pop(code, [])
        for fut in waiters:
            if not fut.done():
                fut.set_result(True)

    async def wait(self, code: str, timeout: float) -> None:
        loop = asyncio.get_running_loop()
        fut: asyncio.Future = loop.create_future()
        self._by_room[code].append(fut)
        try:
            await asyncio.wait_for(asyncio.shield(fut), timeout=timeout)
        except TimeoutError:
            pass
        finally:
            bucket = self._by_room.get(code)
            if bucket and fut in bucket:
                bucket.remove(fut)
            if bucket is not None and not bucket:
                self._by_room.pop(code, None)
