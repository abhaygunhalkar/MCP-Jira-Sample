"""
jira_execution_agent.py
────────────────────────
The main agent that:
  1. Reads backlog.json (produced by the requirements analysis agent)
  2. Opens an MCP session to the Jira MCP server
  3. Loops through every Epic and its Stories
  4. Creates each ticket in Jira in the correct order:
       Epic first → Stories linked to that Epic
  5. Writes a summary report to output/execution_report.json

Usage:
    python src/jira_execution_agent.py
"""

import asyncio
import json
import logging
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from mcp_client import get_mcp_session, list_tools
from jira_tools import create_epic, create_story

# ── Setup ─────────────────────────────────────────────────────────────────────

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# ── Paths ─────────────────────────────────────────────────────────────────────

BASE_DIR    = Path(__file__).resolve().parent.parent
BACKLOG_PATH = (
    BASE_DIR.parent
    / "requirements-analysis-agent"
    / "output"
    / "backlog.json"
)
OUTPUT_DIR  = BASE_DIR / "output"
REPORT_PATH = OUTPUT_DIR / "execution_report.json"


# ── Backlog loader ─────────────────────────────────────────────────────────────

def load_backlog(path: Path) -> dict:
    """
    Loads and validates the backlog.json file.

    Raises:
        FileNotFoundError: if the file doesn't exist
        ValueError: if the JSON structure is missing the 'epics' key
    """
    if not path.exists():
        raise FileNotFoundError(
            f"backlog.json not found at: {path}\n"
            "Make sure the requirements-analysis-agent has run first."
        )

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if "epics" not in data:
        raise ValueError(
            "backlog.json is missing the top-level 'epics' key. "
            "Check your requirements-analysis-agent output."
        )

    logger.info(f"Loaded backlog: {len(data['epics'])} epics found.")
    return data


# ── Report writer ──────────────────────────────────────────────────────────────

def save_report(report: dict) -> None:
    """Saves the execution report to output/execution_report.json."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    logger.info(f"Execution report saved to: {REPORT_PATH}")


# ── Core agent logic ───────────────────────────────────────────────────────────

async def run_agent() -> None:
    """
    Main agent loop.

    For each epic in the backlog:
      - Creates the Epic in Jira
      - For each user story inside the epic:
          - Creates the Story in Jira linked to the Epic

    Collects results into a report and saves it.
    """

    # 1. Load the backlog
    backlog = load_backlog(BACKLOG_PATH)
    epics   = backlog["epics"]

    # 2. Prepare the execution report structure
    report = {
        "run_at":        datetime.now().isoformat(),
        "project_key":   os.getenv("JIRA_PROJECT_KEY", "UNKNOWN"),
        "jira_url":      os.getenv("JIRA_URL", "UNKNOWN"),
        "total_epics":   len(epics),
        "total_stories": sum(len(e.get("user_stories", [])) for e in epics),
        "epics":         [],
        "errors":        [],
    }

    logger.info(
        f"Starting Jira agent — "
        f"{report['total_epics']} epics, "
        f"{report['total_stories']} stories to create."
    )

    # 3. Open ONE MCP session for the entire run (efficient — no reconnecting)
    async with get_mcp_session() as session:

        # Optional: log available tools on first run so you can see what's there
        tools = await list_tools(session)
        logger.info(f"MCP server has {len(tools)} tools available.")

        # 4. Loop through each Epic
        for epic_data in epics:
            epic_name        = epic_data.get("epic_name", "Unnamed Epic")
            epic_description = epic_data.get("epic_description", "")
            user_stories     = epic_data.get("user_stories", [])

            epic_report = {
                "epic_name":    epic_name,
                "epic_key":     None,
                "status":       "pending",
                "stories":      [],
            }

            # 5. Create the Epic
            try:
                epic_key = await create_epic(
                    session=session,
                    epic_name=epic_name,
                    epic_description=epic_description,
                )
                epic_report["epic_key"] = epic_key
                epic_report["status"]   = "created"

            except Exception as e:
                error_msg = f"Failed to create Epic '{epic_name}': {e}"
                logger.error(error_msg)
                epic_report["status"] = "failed"
                epic_report["error"]  = error_msg
                report["errors"].append(error_msg)
                report["epics"].append(epic_report)
                # Skip stories if Epic creation failed
                continue

            # 6. Loop through Stories inside this Epic
            for story_data in user_stories:
                story_title       = story_data.get("story_title", "Unnamed Story")
                story_description = story_data.get("story_description", "")
                acceptance_criteria = story_data.get("acceptance_criteria", [])

                story_report = {
                    "story_title": story_title,
                    "story_key":   None,
                    "status":      "pending",
                }

                try:
                    story_key = await create_story(
                        session=session,
                        story_title=story_title,
                        story_description=story_description,
                        acceptance_criteria=acceptance_criteria,
                        epic_key=epic_key,
                    )
                    story_report["story_key"] = story_key
                    story_report["status"]    = "created"

                except Exception as e:
                    error_msg = (
                        f"Failed to create Story '{story_title}' "
                        f"under Epic {epic_key}: {e}"
                    )
                    logger.error(error_msg)
                    story_report["status"] = "failed"
                    story_report["error"]  = error_msg
                    report["errors"].append(error_msg)

                epic_report["stories"].append(story_report)

                # Small delay to avoid hitting Jira API rate limits
                await asyncio.sleep(0.5)

            report["epics"].append(epic_report)

    # 7. Final summary
    created_epics   = sum(1 for e in report["epics"] if e["status"] == "created")
    created_stories = sum(
        1 for e in report["epics"]
        for s in e["stories"]
        if s["status"] == "created"
    )

    logger.info("─" * 60)
    logger.info(f"✅  Run complete!")
    logger.info(f"    Epics created :  {created_epics} / {report['total_epics']}")
    logger.info(f"    Stories created: {created_stories} / {report['total_stories']}")
    if report["errors"]:
        logger.warning(f"    Errors        :  {len(report['errors'])}")
        for err in report["errors"]:
            logger.warning(f"      • {err}")
    logger.info("─" * 60)

    # 8. Save report
    save_report(report)

    # 9. Print a clean ticket summary to the console
    print("\n" + "═" * 60)
    print("  JIRA TICKET CREATION SUMMARY")
    print("═" * 60)
    for epic in report["epics"]:
        status_icon = "✅" if epic["status"] == "created" else "❌"
        print(f"\n{status_icon}  EPIC  [{epic.get('epic_key', 'FAILED')}]  {epic['epic_name']}")
        for story in epic.get("stories", []):
            s_icon = "  ✅" if story["status"] == "created" else "  ❌"
            print(f"{s_icon}  STORY [{story.get('story_key', 'FAILED')}]  {story['story_title']}")
    print("\n" + "═" * 60)
    print(f"  Report saved to: {REPORT_PATH}")
    print("═" * 60 + "\n")


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    asyncio.run(run_agent())