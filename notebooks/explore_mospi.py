"""Fetch MoSPI quarterly GDP growth (new 2022-23 base) and print the raw response."""
import asyncio

from mcp import ClientSession

try:
    from mcp.client.streamable_http import streamablehttp_client as http_client
except ImportError:
    from mcp.client.streamable_http import streamable_http_client as http_client

URL = "https://mcp.mospi.gov.in"
QUERY = "stat-context-checker: verify GDP growth figures quoted in news"


def text_of(result):
    return "".join(getattr(p, "text", "") for p in result.content)


async def main():
    async with http_client(URL) as (read, write, *_):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool("get_data", {
                "dataset": "NAS",
                "filters": {
                    "base_year": "2022-23",
                    "series": "Current",
                    "frequency_code": "Quarterly",
                    "indicator_code": "22",          # GDP Growth Rate
                    "year": "2025-26,2026-27",
                    "Format": "JSON",
                    "limit": "50",
                },
                "user_query": QUERY,
            })
            print(text_of(res)[:5000])


asyncio.run(main())