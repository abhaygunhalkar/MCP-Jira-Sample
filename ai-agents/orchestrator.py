"""
orchestrator.py
───────────────
Lives at: ai-agents/orchestrator.py

Coordinates the two-agent pipeline:

    Step 1 — Requirements Analysis Agent
        Reads the FDD document and generates backlog.json

    Step 2 — Human Approval Checkpoint
        Displays a summary and asks for confirmation
        before any tickets are created in Jira

    Step 3 — Jira Execution Agent
        Reads backlog.json and creates all Epics + Stories
        in Jira via MCP

Folder context:
    ai-agents/
    ├── orchestrator.py                          ← YOU ARE HERE
    ├── requirements-analysis-agent/
    │   ├── src/requirements_analysis_agent.py
    │   └── output/backlog.json
    └── jira-execution-agent/
        ├── src/jira_execution_agent.py
        └── output/execution_report.json

Usage:
    # From inside ai-agents/
    python orchestrator.py --fdd requirements-analysis-agent/docs/jira-Functional_Requirement_Document.docx

    # Skip the approval prompt (useful for automation)
    
"""

import argparse
import asyncio
import json
import logging
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# ── Logging setup ─────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("orchestrator")

# ── Paths (relative to ai-agents/) ───────────────────────────────────────────

BASE_DIR = Path(__file__).resolve().parent

ANALYSIS_AGENT_SCRIPT = (
    BASE_DIR / "requirements-analysis-agent" / "src" / "requirements_analysis_agent.py"
)
ANALYSIS_AGENT_VENV_PYTHON = (
    BASE_DIR / "requirements-analysis-agent" / "venv" / "bin" / "python"
)

EXECUTION_AGENT_SCRIPT = (
    BASE_DIR / "jira-execution-agent" / "src" / "jira_execution_agent.py"
)
EXECUTION_AGENT_VENV_PYTHON = (
    BASE_DIR / "jira-execution-agent" / "venv" / "bin" / "python"
)

BACKLOG_PATH = (
    BASE_DIR / "requirements-analysis-agent" / "output" / "backlog.json"
)
EXECUTION_REPORT_PATH = (
    BASE_DIR / "jira-execution-agent" / "output" / "execution_report.json"
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _print_banner(title: str) -> None:
    width = 62
    print("\n" + "═" * width)
    print(f"  {title}")
    print("═" * width)


def _validate_paths() -> None:
    """Checks that all required scripts and venvs exist before starting."""
    required = {
        "Analysis agent script":    ANALYSIS_AGENT_SCRIPT,
        "Analysis agent venv":      ANALYSIS_AGENT_VENV_PYTHON,
        "Execution agent script":   EXECUTION_AGENT_SCRIPT,
        "Execution agent venv":     EXECUTION_AGENT_VENV_PYTHON,
    }
    missing = [name for name, path in required.items() if not path.exists()]
    if missing:
        print("\n❌  Orchestrator cannot start. Missing:")
        for m in missing:
            print(f"    • {m}")
        print(
            "\nMake sure both agents are set up and their venvs are created.\n"
            "See each agent's README.md for setup instructions."
        )
        sys.exit(1)


def _load_backlog() -> dict:
    """Loads and validates the backlog.json produced by Agent 1."""
    if not BACKLOG_PATH.exists():
        raise FileNotFoundError(
            f"backlog.json not found at {BACKLOG_PATH}\n"
            "The Analysis Agent may have failed to write its output."
        )
    with open(BACKLOG_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    if "epics" not in data:
        raise ValueError(
            "backlog.json is missing the 'epics' key. "
            "The Analysis Agent output may be malformed."
        )
    return data


def _print_backlog_summary(backlog: dict) -> None:
    """Prints a human-readable summary of what was found in the backlog."""
    epics = backlog["epics"]
    total_stories = sum(len(e.get("user_stories", [])) for e in epics)

    _print_banner("BACKLOG SUMMARY — REVIEW BEFORE CREATING JIRA TICKETS")
    print(f"\n  📦  Epics   : {len(epics)}")
    print(f"  📋  Stories : {total_stories}\n")

    for i, epic in enumerate(epics, 1):
        print(f"  Epic {i}: {epic['epic_name']}")
        for story in epic.get("user_stories", []):
            print(f"    • {story['story_title']}")
    print()


def _ask_approval() -> bool:
    """Prompts the user for approval. Returns True if approved."""
    while True:
        answer = input("  ➤  Create these tickets in Jira? (y/n): ").strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("  Please enter y or n.")


# ── Step 1: Run Analysis Agent ────────────────────────────────────────────────

def run_analysis_agent(fdd_path: Path) -> None:
    """
    Runs the Requirements Analysis Agent as a subprocess.
    Uses the agent's own venv Python to ensure correct dependencies.

    Args:
        fdd_path: Absolute path to the FDD document
    """
    _print_banner("STEP 1 — REQUIREMENTS ANALYSIS AGENT")
    logger.info(f"FDD document : {fdd_path}")
    logger.info(f"Agent script : {ANALYSIS_AGENT_SCRIPT}")
    logger.info("Starting analysis agent...")

    result = subprocess.run(
        [str(ANALYSIS_AGENT_VENV_PYTHON), str(ANALYSIS_AGENT_SCRIPT), str(fdd_path)],
        capture_output=False,   # Stream output directly to terminal
        text=True,
        cwd=str(BASE_DIR / "requirements-analysis-agent"),
    )

    if result.returncode != 0:
        logger.error("Analysis Agent exited with errors.")
        sys.exit(1)

    logger.info("✅  Analysis Agent completed successfully.")


# ── Step 2: Human Approval Checkpoint ────────────────────────────────────────

def approval_checkpoint(auto_approve: bool) -> bool:
    """
    Loads the backlog, shows a summary, and asks the user to confirm
    before proceeding to create Jira tickets.

    Args:
        auto_approve: If True, skips the prompt and proceeds automatically

    Returns:
        True if approved, False if rejected
    """
    _print_banner("STEP 2 — HUMAN APPROVAL CHECKPOINT")

    backlog = _load_backlog()
    _print_backlog_summary(backlog)

    if auto_approve:
        logger.info("--auto-approve flag set. Skipping prompt.")
        return True

    approved = _ask_approval()

    if not approved:
        print("\n  ⏹   Cancelled by user. No Jira tickets were created.\n")
        return False

    print("\n  ✅  Approved. Proceeding to Jira ticket creation...\n")
    return True


# ── Step 3: Run Execution Agent ───────────────────────────────────────────────

def run_execution_agent() -> None:
    """
    Runs the Jira Execution Agent as a subprocess.
    Uses the agent's own venv Python to ensure correct dependencies.
    """
    _print_banner("STEP 3 — JIRA EXECUTION AGENT")
    logger.info(f"Agent script : {EXECUTION_AGENT_SCRIPT}")
    logger.info("Starting execution agent...")

    result = subprocess.run(
        [str(EXECUTION_AGENT_VENV_PYTHON), str(EXECUTION_AGENT_SCRIPT)],
        capture_output=False,   # Stream output directly to terminal
        text=True,
        cwd=str(BASE_DIR / "jira-execution-agent"),
    )

    if result.returncode != 0:
        logger.error("Execution Agent exited with errors.")
        sys.exit(1)

    logger.info("✅  Execution Agent completed successfully.")


# ── Final Summary ─────────────────────────────────────────────────────────────

def print_final_summary(start_time: datetime) -> None:
    """Prints the overall pipeline summary after both agents complete."""
    duration = (datetime.now() - start_time).seconds

    _print_banner("PIPELINE COMPLETE")

    # Load execution report if it exists
    if EXECUTION_REPORT_PATH.exists():
        with open(EXECUTION_REPORT_PATH, "r", encoding="utf-8") as f:
            report = json.load(f)

        created_epics = sum(
            1 for e in report.get("epics", []) if e.get("status") == "created"
        )
        created_stories = sum(
            1
            for e in report.get("epics", [])
            for s in e.get("stories", [])
            if s.get("status") == "created"
        )
        errors = len(report.get("errors", []))

        print(f"\n  ✅  Epics created   : {created_epics}")
        print(f"  ✅  Stories created : {created_stories}")
        if errors:
            print(f"  ⚠️   Errors          : {errors}")
        print(f"  ⏱️   Duration        : {duration}s")
        print(f"\n  📄  Backlog report  : {BACKLOG_PATH}")
        print(f"  📄  Jira report     : {EXECUTION_REPORT_PATH}")
    else:
        print(f"\n  ⏱️  Duration: {duration}s")

    print("\n" + "═" * 62 + "\n")


# ── Entry Point ───────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Orchestrator — coordinates the Requirements Analysis and Jira Execution agents."
    )
    parser.add_argument(
        "--fdd",
        required=True,
        help="Path to the Functional Design Document (PDF, MD, or TXT)",
    )
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Skip the human approval checkpoint and create tickets automatically",
    )
    args = parser.parse_args()

    fdd_path = Path(args.fdd).resolve()
    if not fdd_path.exists():
        print(f"\n❌  FDD file not found: {fdd_path}\n")
        sys.exit(1)

    start_time = datetime.now()

    _print_banner("🤖  AI AGENTS ORCHESTRATOR")
    print(f"\n  FDD Document : {fdd_path}")
    print(f"  Auto-approve : {args.auto_approve}")
    print(f"  Started at   : {start_time.strftime('%Y-%m-%d %H:%M:%S')}\n")

    # Pre-flight checks
    _validate_paths()

    # Step 1 — Analysis Agent
    run_analysis_agent(fdd_path)

    # Step 2 — Human Approval
    approved = approval_checkpoint(auto_approve=args.auto_approve)
    if not approved:
        sys.exit(0)

    # Step 3 — Execution Agent
    run_execution_agent()

    # Done
    print_final_summary(start_time)


if __name__ == "__main__":
    main()