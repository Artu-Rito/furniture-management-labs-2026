"""NFR-1: 50 одновременных запросов чтения и отдельная серия входа."""

import asyncio
import json
import os
import time

import httpx


async def main():
    base = os.getenv("BASE_URL", "http://127.0.0.1:8000")
    async with httpx.AsyncClient(base_url=base, timeout=30) as client:

        async def request(index, login=False):
            start = time.perf_counter()
            if login:
                result = await client.post(
                    "/auth/login",
                    json={
                        "email": os.getenv("MANAGER_EMAIL", "manager@example.com"),
                        "password": os.getenv("MANAGER_PASSWORD", "Manager-demo-42"),
                    },
                )
            else:
                result = await client.get("/products" if index % 2 else "/health")
            assert result.status_code == 200
            return time.perf_counter() - start

        for kind, login in (("read", False), ("login", True)):
            values = await asyncio.gather(*(request(i, login) for i in range(50)))
            print(
                json.dumps(
                    {
                        "kind": kind,
                        "concurrency": 50,
                        "max_seconds": round(max(values), 3),
                        "p95_seconds": round(sorted(values)[47], 3),
                        "within_2s": max(values) <= 2,
                    }
                )
            )
            if max(values) > 2:
                raise SystemExit("NFR-1 failed for " + kind)


if __name__ == "__main__":
    asyncio.run(main())
