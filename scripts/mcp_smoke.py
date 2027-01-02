"""Start the MCP server over stdio, as a client would, and call each tool once.

    uv run python scripts/mcp_smoke.py --doc MICROSOFT_2016_10K \
        --question "What was total revenue in FY2016?"

Uses the real services (Qdrant must be running) and makes one LLM call.
"""

import argparse
import asyncio
import sys

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


async def smoke(doc: str, question: str) -> None:
    params = StdioServerParameters(command=sys.executable, args=["-m", "finrag.mcp_server"])
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        init = await session.initialize()
        print(f"server: {init.server_info.name}")
        tools = await session.list_tools()
        print(f"tools: {[tool.name for tool in tools.tools]}")

        filings = await session.call_tool("list_filings", {"company": doc.split("_")[0]})
        print(f"list_filings: {filings.structured_content}")

        found = await session.call_tool("search_filing", {"question": question, "doc_name": doc})
        hits = (found.structured_content or {}).get("hits", [])
        print(f"search_filing: pages {[hit['page'] for hit in hits]}")

        answer = await session.call_tool("answer_question", {"question": question, "doc_name": doc})
        body = answer.structured_content or {}
        print(f"answer_question: error={answer.is_error}")
        print(f"  {body.get('answer')}")
        print(f"  citations: {body.get('citations')}  timings: {body.get('timings_ms')}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--doc", default="MICROSOFT_2016_10K")
    parser.add_argument("--question", default="What was total revenue in FY2016?")
    args = parser.parse_args()
    asyncio.run(smoke(args.doc, args.question))


if __name__ == "__main__":
    main()
