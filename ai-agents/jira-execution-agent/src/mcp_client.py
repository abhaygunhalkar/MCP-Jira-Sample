"""
mcp_client.py
─────────────
Spawns the mcp-atlassian MCP server as a subprocess and provides a clean
interface for the agent to:
  - discover available Jira tools
  - call those tools and get back results
"""

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def _build_server_params() -> StdioServerParameters:
    """
    Build the parameters needed to launch the mcp-atlassian server.
    Reads credentials from the .env file and passes them as environment
    variables to the child process.
    """
    jira_url      = os.getenv("JIRA_BASE_URL")
    jira_username = os.getenv("JIRA_EMAIL")
    jira_token    = os.getenv("JIRA_API_TOKEN")

    if not all([jira_url, jira_username, jira_token]):
        raise EnvironmentError(
            "Missing one or more required env vars: "
            "JIRA_URL, JIRA_USERNAME, JIRA_API_TOKEN"
        )

    return StdioServerParameters(
        command="uvx",
        args=["mcp-atlassian", "--transport", "stdio"],
        env={
            "JIRA_URL":       jira_url,
            "JIRA_USERNAME":  jira_username,
            "JIRA_API_TOKEN": jira_token,
        },
    )


@asynccontextmanager
async def get_mcp_session():
    """
    Async context manager that:
      1. Spawns the mcp-atlassian subprocess
      2. Yields an active MCP ClientSession
      3. Cleans up automatically on exit

    Usage:
        async with get_mcp_session() as session:
            tools = await list_tools(session)
    """
    server_params = _build_server_params()
    logger.info("Starting MCP server: uvx mcp-atlassian ...")

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            logger.info("MCP session initialised successfully.")
            yield session


async def list_tools(session: ClientSession) -> list[dict]:
    """
    Returns a list of all tools exposed by the MCP server.
    Each tool has: name, description, inputSchema.
    """
    response = await session.list_tools()
    tools = [
        {
            "name":        tool.name,
            "description": tool.description,
            "input_schema": tool.inputSchema,
        }
        for tool in response.tools
    ]
    logger.info(f"Discovered {len(tools)} tools from MCP server.")
    return tools


async def call_tool(session: ClientSession, tool_name: str, arguments: dict) -> str:
    """
    Calls a single MCP tool and returns the text result.

    Args:
        session:    Active MCP ClientSession
        tool_name:  e.g. "jira_create_issue"
        arguments:  Dict of arguments matching the tool's inputSchema

    Returns:
        String response from the tool
    """
    logger.info(f"Calling tool '{tool_name}' with args: {json.dumps(arguments, indent=2)}")

    result = await session.call_tool(tool_name, arguments=arguments)

    # MCP returns a list of content blocks — extract the text
    text_output = "\n".join(
        block.text for block in result.content if hasattr(block, "text")
    )

    logger.info(f"Tool '{tool_name}' responded: {text_output[:200]}...")
    return text_output


# ── Quick connection test ─────────────────────────────────────────────────────

async def _test_connection():
    """Run this directly to verify your MCP server + Jira credentials work."""
    async with get_mcp_session() as session:
        tools = await list_tools(session)
        print("\n✅  Connected! Available Jira tools:\n")
        for t in tools:
            print(f"  • {t['name']}: {t['description']}")


if __name__ == "__main__":
    asyncio.run(_test_connection())