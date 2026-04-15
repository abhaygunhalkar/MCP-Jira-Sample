# Jira Execution Agent

A Python-based AI agent that reads a structured backlog JSON file (produced by the Requirements Analysis Agent) and automatically creates Epics and User Stories in Jira using the **Model Context Protocol (MCP)**.

---

## Overview

This is the **second agent** in a two-agent pipeline:

```
Agent 1 — Requirements Analysis Agent
    Reads FDD document → generates backlog.json
                                │
                                ▼
Agent 2 — Jira Execution Agent (this agent)
    Reads backlog.json → creates Jira tickets via MCP
```

The Jira Execution Agent is a **tool-use agent** — it does not reason about requirements. Its sole responsibility is to faithfully translate a structured backlog into Jira tickets in the correct order (Epic first, then Stories linked to their Epic).

---

## Architecture

```
jira-execution-agent/
├── src/
│   ├── __init__.py
│   ├── jira_execution_agent.py   ← Main agent loop
│   ├── jira_tools.py             ← Jira action wrappers (create epic, story)
│   └── mcp_client.py             ← MCP server session manager
├── output/
│   └── execution_report.json     ← Auto-generated run report
├── .env                          ← Credentials (never commit)
├── requirements.txt
└── README.md
```

---

## How It Works

### 1. MCP Connection (`mcp_client.py`)

The agent spawns the `mcp-atlassian` MCP server as a local subprocess and communicates with it over stdio using the Model Context Protocol.

```
jira_execution_agent.py
        │
        ▼
mcp_client.py  ──(stdio)──►  uvx mcp-atlassian  ──(REST)──►  Jira Cloud API
```

Key functions:

| Function | Purpose |
|---|---|
| `get_mcp_session()` | Async context manager — spawns MCP server, yields active session, cleans up |
| `list_tools()` | Discovers all tools available from the MCP server at runtime |
| `call_tool()` | Executes a named Jira tool with given arguments |

### 2. Jira Actions (`jira_tools.py`)

Wraps raw MCP tool calls into clean, purpose-built functions.

| Function | Jira Action |
|---|---|
| `create_epic()` | Creates an Epic in Jira, returns the issue key (e.g. `SCRUM-9`) |
| `create_story()` | Creates a Story linked to an Epic via the `parent` field |
| `format_acceptance_criteria()` | Formats AC list into Jira-flavoured wiki markup |

### 3. Agent Loop (`jira_execution_agent.py`)

```
load backlog.json
        │
        ▼
open ONE MCP session (efficient — no reconnecting per ticket)
        │
        ├── for each Epic:
        │       create_epic()  →  captures epic_key
        │           │
        │           └── for each Story in Epic:
        │                   create_story(epic_key=...)
        │                   asyncio.sleep(0.5)  ← rate limit guard
        │
        ▼
save execution_report.json
print ticket summary to console
```

---

## Prerequisites

| Requirement | Version |
|---|---|
| Python | 3.10+ |
| uv / uvx | Latest |
| Jira Cloud account | With API token |
| mcp-atlassian | Installed via uvx (no manual install needed) |

---

## Setup

### 1. Clone and activate the virtual environment

```bash
cd jira-execution-agent
source venv/bin/activate        # Mac/Linux
# venv\Scripts\activate         # Windows
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Install uvx (MCP server runner)

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.zshrc   # or ~/.bashrc
```

### 4. Configure credentials

Copy `.env.example` to `.env` and fill in your values:

```bash
# ── OpenAI ───────────────────────────────────────
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4o

# ── Jira ─────────────────────────────────────────
JIRA_URL=https://your-domain.atlassian.net
JIRA_USERNAME=your_email@atlassian.com
JIRA_API_TOKEN=your_api_token_here
JIRA_PROJECT_KEY=SCRUM
```

> Get your Jira API token at: https://id.atlassian.com/manage-profile/security/api-tokens

### 5. Ensure `backlog.json` exists

The agent expects the backlog at this path (produced by Agent 1):

```
../requirements-analysis-agent/output/backlog.json
```

---

## Input Format

The agent expects `backlog.json` in this exact structure:

```json
{
  "epics": [
    {
      "epic_name": "Account Sync & Tier Management",
      "epic_description": "Manage user account synchronization...",
      "user_stories": [
        {
          "story_title": "Sync User Accounts",
          "story_description": "As a user, I want my account...",
          "acceptance_criteria": [
            "User account status is updated in real-time.",
            "Tier status changes are reflected within 24 hours."
          ]
        }
      ]
    }
  ]
}
```

---

## Running the Agent

### Test MCP connection first

```bash
python src/mcp_client.py
```

Expected output: a list of 40+ available Jira tools. If this works, your credentials and MCP server are configured correctly.

### Run the full agent

```bash
python src/jira_execution_agent.py
```

### Expected console output

```
══════════════════════════════════════════════════════════════
  JIRA TICKET CREATION SUMMARY
══════════════════════════════════════════════════════════════

✅  EPIC  [SCRUM-9]   Account Sync & Tier Management
  ✅  STORY [SCRUM-10]  Sync User Accounts

✅  EPIC  [SCRUM-11]  Points Accrual & Ledger
  ✅  STORY [SCRUM-12]  Accrue Points on Purchases
  ✅  STORY [SCRUM-13]  Deduct Points on Refunds

✅  EPIC  [SCRUM-14]  Redemption & Checkout Integration
  ✅  STORY [SCRUM-15]  Redeem Points at Checkout

✅  EPIC  [SCRUM-16]  Administrative & Reporting Tools
  ✅  STORY [SCRUM-17]  Point Adjustment Tool
  ✅  STORY [SCRUM-18]  Generate Liability Report
  ✅  STORY [SCRUM-19]  Set Blackout Dates

══════════════════════════════════════════════════════════════
  Report saved to: output/execution_report.json
══════════════════════════════════════════════════════════════
```

---

## Output

After each run, an `execution_report.json` is saved to the `output/` folder:

```json
{
  "run_at": "2026-04-13T15:51:00",
  "project_key": "SCRUM",
  "jira_url": "https://your-domain.atlassian.net",
  "total_epics": 4,
  "total_stories": 7,
  "epics": [
    {
      "epic_name": "Account Sync & Tier Management",
      "epic_key": "SCRUM-9",
      "status": "created",
      "stories": [
        {
          "story_title": "Sync User Accounts",
          "story_key": "SCRUM-10",
          "status": "created"
        }
      ]
    }
  ],
  "errors": []
}
```

---

## MCP Concepts Explained

**What is MCP?**
The Model Context Protocol is an open standard that lets AI agents communicate with external tools (like Jira, GitHub, Slack) through a consistent interface. Instead of writing custom API integrations, you connect to an MCP server that exposes tools the agent can discover and call dynamically.

**How this agent uses MCP:**

| MCP Concept | This Agent |
|---|---|
| MCP Server | `uvx mcp-atlassian` — runs as a local subprocess |
| Transport | `stdio` — agent and server talk via stdin/stdout |
| Tool Discovery | `list_tools()` — agent asks server what it can do |
| Tool Call | `call_tool("jira_create_issue", {...})` — agent instructs server to act |
| Session | One session per full run — opened once, reused for all tickets |

---

## Troubleshooting

| Error | Cause | Fix |
|---|---|---|
| `Missing env vars` | `.env` not filled in | Check `JIRA_URL`, `JIRA_USERNAME`, `JIRA_API_TOKEN` |
| `backlog.json not found` | Agent 1 hasn't run yet | Run the Requirements Analysis Agent first |
| `Issue type 'Epic' not found` | Warning only — harmless | Epic still gets created correctly |
| `Field cannot be set` | Wrong custom field ID | Remove `additional_fields` from Epic creation |
| `expected 'key' to be a string` | Wrong parent field format | Pass `parent` as a string, not `{"key": "..."}` |
| MCP server won't start | `uvx` not installed | Run `curl -LsSf https://astral.sh/uv/install.sh \| sh` |

---

## Dependencies

```
openai>=1.30.0        # OpenAI SDK
python-dotenv>=1.0.0  # .env file loader
mcp>=1.0.0            # Model Context Protocol client
pymupdf>=1.24.0       # PDF support for FDD reading
requests>=2.31.0      # HTTP fallback
```

MCP server (no pip install needed — runs via uvx):
```
mcp-atlassian         # by sooperset — Jira + Confluence MCP server
```

---

## Security Notes

- Never commit `.env` to version control — it contains your Jira API token
- `.gitignore` already excludes `.env` and `venv/`
- The MCP server runs locally — your credentials never leave your machine
- Jira API tokens can be revoked at any time at https://id.atlassian.com/manage-profile/security/api-tokens