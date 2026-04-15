"""
discover_jira.py
─────────────────
Inspects an existing Epic to find correct custom field IDs,
and tests Epic creation without additional_fields.

Usage:
    python src/discover_jira.py
"""

import asyncio
from mcp_client import get_mcp_session, call_tool


async def discover():
    async with get_mcp_session() as session:

        # 1. Get full details of the existing Epic SCRUM-7
        print("\n" + "═" * 60)
        print("  FULL FIELDS ON EXISTING EPIC (SCRUM-7)")
        print("═" * 60)
        result = await call_tool(
            session=session,
            tool_name="jira_get_issue",
            arguments={"issue_key": "SCRUM-7"},
        )
        print(result)

        # 2. Try creating an Epic WITHOUT any additional_fields
        print("\n" + "═" * 60)
        print("  TEST: CREATE EPIC (no additional_fields)")
        print("═" * 60)
        result2 = await call_tool(
            session=session,
            tool_name="jira_create_issue",
            arguments={
                "project_key": "SCRUM",
                "summary":     "TEST EPIC - DELETE ME",
                "issue_type":  "Epic",
                "description": "Test epic to verify creation works.",
            },
        )
        print(result2)


asyncio.run(discover())