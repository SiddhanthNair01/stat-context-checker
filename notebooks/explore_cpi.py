"""Fetch MoSPI CPI for Jul-Sep 2026 (All India; rural/urban/combined; general and food)."""
import asyncio

from mcp import ClientSession

try:
    from mcp.client.streamable_http import streamablehttp_client as http_client
except ImportError:
    from mcp.client.streamable_http import streamable_http_client as http_client

URL = "https://mcp.mospi.gov.in"
QUERY = "stat-context-checker: compare GDP deflator with CPI inflation"


def text_of(result):
    return "".join(getattr(p, "text", "") for p in result.content)


async def main():
    async with http_client(URL) as (read, write, *_):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool("get_data", {
                "dataset": "CPI",
                "filters": {
                    "base_year": "2024",
                    "series": "Current",
                    "year": "2026",
                    "month_code": "7,8,9",
                    "state_code": "1",
                    "sector_code": "1,2,3",
                    "division_code": "0,1",
                    "Format": "JSON",
                    "limit": "50",
                },
                "user_query": QUERY,
            })
            print(text_of(res)[:5000])


asyncio.run(main())