"""
jira_tools.py
─────────────
High-level Jira actions used by the agent.
Each function wraps a specific MCP tool call into a clean interface.

Functions:
  - create_epic()   → Creates a Jira Epic, returns the epic key (e.g. LOY-1)
  - create_story()  → Creates a Story linked to an Epic, returns the story key
  - format_acceptance_criteria() → Formats AC list into Jira description text
"""

import json
import logging
import os

from mcp import ClientSession

from mcp_client import call_tool

logger = logging.getLogger(__name__)


def format_acceptance_criteria(criteria: list[str]) -> str:
    """
    Converts a list of acceptance criteria strings into a
    formatted Jira description block.

    Example output:
        *Acceptance Criteria:*
        # User account status is updated in real-time.
        # Tier status changes are reflected within 24 hours.
    """
    if not criteria:
        return ""

    lines = ["*Acceptance Criteria:*"]
    for item in criteria:
        lines.append(f"# {item}")

    return "\n".join(lines)


async def create_epic(
    session: ClientSession,
    epic_name: str,
    epic_description: str,
) -> str:
    """
    Creates a Jira Epic.

    Args:
        session:          Active MCP ClientSession
        epic_name:        The name/title of the epic
        epic_description: A short description of the epic

    Returns:
        The Jira issue key of the created epic (e.g. "LOY-1")
    """
    project_key = os.getenv("JIRA_PROJECT_KEY")
    if not project_key:
        raise EnvironmentError("JIRA_PROJECT_KEY is not set in your .env file.")

    logger.info(f"Creating Epic: '{epic_name}'")

    result = await call_tool(
        session=session,
        tool_name="jira_create_issue",
        arguments={
            "project_key": project_key,
            "summary":     epic_name,
            "issue_type":  "Epic",
            "description": epic_description,
        },
    )

    # The MCP tool returns a JSON string — parse the issue key from it
    epic_key = _extract_issue_key(result, label="Epic")
    logger.info(f"✅  Epic created: {epic_key}")
    return epic_key


async def create_story(
    session: ClientSession,
    story_title: str,
    story_description: str,
    acceptance_criteria: list[str],
    epic_key: str,
) -> str:
    """
    Creates a Jira Story and links it to the given Epic.

    Args:
        session:             Active MCP ClientSession
        story_title:         The story title (summary in Jira)
        story_description:   The full user story text
        acceptance_criteria: List of AC strings
        epic_key:            The parent Epic's Jira key (e.g. "LOY-1")

    Returns:
        The Jira issue key of the created story (e.g. "LOY-2")
    """
    project_key = os.getenv("JIRA_PROJECT_KEY")
    if not project_key:
        raise EnvironmentError("JIRA_PROJECT_KEY is not set in your .env file.")

    # Build full description = user story + acceptance criteria
    ac_text = format_acceptance_criteria(acceptance_criteria)
    full_description = f"{story_description}\n\n{ac_text}" if ac_text else story_description

    logger.info(f"  Creating Story: '{story_title}' under Epic {epic_key}")

    result = await call_tool(
        session=session,
        tool_name="jira_create_issue",
        arguments={
            "project_key": project_key,
            "summary":     story_title,
            "issue_type":  "Story",
            "description": full_description,
            # Link story to Epic — pass the epic key directly as a string
            "additional_fields": json.dumps({
                "parent": epic_key
            }),
        },
    )

    story_key = _extract_issue_key(result, label="Story")
    logger.info(f"  ✅  Story created: {story_key} → linked to {epic_key}")
    return story_key


def _extract_issue_key(mcp_result: str, label: str = "Issue") -> str:
    """
    Parses the issue key from the MCP tool response string.

    The mcp-atlassian server returns plain text like:
        "Successfully created issue LOY-3"
    or a JSON string containing a 'key' field.

    Args:
        mcp_result: Raw string response from call_tool()
        label:      Used only for error messages (e.g. "Epic", "Story")

    Returns:
        The issue key string (e.g. "LOY-3")

    Raises:
        ValueError: If no issue key could be found in the response
    """
    import re

    # Try JSON first
    try:
        data = json.loads(mcp_result)
        if isinstance(data, dict):
            # mcp-atlassian wraps the result: {"message": "...", "issue": {"key": "SCRUM-8"}}
            if "issue" in data and isinstance(data["issue"], dict):
                if "key" in data["issue"]:
                    return data["issue"]["key"]
            # Fallback: top-level key field
            for field in ("key", "issueKey", "issue_key"):
                if field in data:
                    return data[field]
    except (json.JSONDecodeError, TypeError):
        pass

    # Fall back to regex — look for patterns like "LOY-3" or "PROJ-123"
    match = re.search(r"\b([A-Z][A-Z0-9]+-\d+)\b", mcp_result)
    if match:
        return match.group(1)

    raise ValueError(
        f"Could not extract {label} key from MCP response:\n{mcp_result}"
    )