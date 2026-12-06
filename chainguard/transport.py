import asyncio
import random

import httpx


class UpstreamError(Exception):
    """Safe public error: deliberately excludes URLs, headers and response bodies."""


class Transport:
    def __init__(self, client: httpx.AsyncClient, concurrency=4, attempts=3, delay=0.25):
        if concurrency < 1 or attempts < 1 or delay < 0:
            raise ValueError("Invalid transport limits")
        self.client = client
        self.semaphore = asyncio.Semaphore(concurrency)
        self.attempts = attempts
        self.delay = delay

    async def post(self, url, *, payload, headers=None):
        for attempt in range(self.attempts):
            try:
                async with self.semaphore:
                    response = await self.client.post(url, json=payload, headers=headers, timeout=20)
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt + 1 < self.attempts:
                        await asyncio.sleep(self.delay * 2**attempt + random.uniform(0, self.delay))
                        continue
                response.raise_for_status()
                return response.json()
            except (httpx.TimeoutException, httpx.NetworkError):
                if attempt + 1 < self.attempts:
                    await asyncio.sleep(self.delay * 2**attempt)
                    continue
                raise UpstreamError("Upstream unavailable after bounded retries") from None
            except (httpx.HTTPStatusError, ValueError):
                raise UpstreamError("Upstream rejected request or returned invalid JSON") from None
        raise UpstreamError("Upstream unavailable")
