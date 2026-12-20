"""Fetch PLFS monthly unemployment (All India, 15+ and youth, rural/urban/both) to see the row shape."""
import asyncio

from mcp import ClientSession

try:
    from mcp.client.streamable_http import streamablehttp_client as http_client
except ImportError:
    from mcp.client.streamable_http import streamable_http_client as http_client

URL = "https://mcp.mospi.gov.in"
QUERY = "stat-context-checker: unemployment context (participation, youth)"


def text_of(result):
    return "".join(getattr(p, "text", "") for p in result.content)


async def main():
    async with http_client(URL) as (read, write, *_):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool("get_data", {
                "dataset": "PLFS",
                "filters": {
                    "indicator_code": "3",      # unemployment rate (one indicator per call)
                    "frequency_code": "3",      # monthly
                    "year": "2026",
                    "month_code": "10,11",
                    "state_code": "99",         # All India
                    "gender_code": "3",         # everyone
                    "age_code": "1,2",          # 15+ and 15-29
                    "sector_code": "1,2,3",     # rural, urban, both
                    "limit": "50",
                },
                "user_query": QUERY,
            })
            print(text_of(res)[:4000])


asyncio.run(main())