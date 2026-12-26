
import os
import asyncio
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


# Load the API key from backend/.env
ENV_FILE = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=ENV_FILE)

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise RuntimeError("GEMINI_API_KEY is missing from backend/.env")


# Connect to Gemini
client = genai.Client(api_key=api_key)

# Existing MCP server
MCP_URL = "http://127.0.0.1:8001/mcp"


def test_gemini():
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents="Say: Twiggy Genie AI connection successful!"
    )
    return response.text


# Connect to MCP and retrieve available tools
async def test_mcp_connection():

    print("\nConnecting to Twiggy MCP server...")

    async with streamablehttp_client(MCP_URL) as (
        read_stream,
        write_stream,
        _
    ):

        async with ClientSession(read_stream, write_stream) as session:

            await session.initialize()

            print("MCP connection initialized!")

            result = await session.list_tools()

            print("\nAvailable MCP tools:")

            for tool in result.tools:
                print(f"- {tool.name}: {tool.description}")

            print(f"\nTotal tools found: {len(result.tools)}")

            return result.tools


if __name__ == "__main__":

    print("Testing MCP connection...")
    asyncio.run(test_mcp_connection())
