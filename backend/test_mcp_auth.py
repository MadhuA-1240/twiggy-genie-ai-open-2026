import asyncio
import requests

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

API_URL = "http://127.0.0.1:8000"
MCP_URL = "http://127.0.0.1:8001/mcp"


async def main():
    # Generate a temporary evaluation token
    response = requests.post(
        f"{API_URL}/api/eval/token",
        json={
            "city": "Guntur",
            "diet": "veg",
            "allergens": [],
            "budget": 500
        },
        timeout=15
    )
    response.raise_for_status()

    token = response.json()["token"]
    print("Evaluation token generated successfully.")

    # Connect to MCP using the token
    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read_stream, write_stream, _):

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            print("Authenticated MCP connection successful!")

            result = await session.call_tool("view_cart", {})
            print("\nCart tool response:")
            print(result)


if __name__ == "__main__":
    asyncio.run(main())