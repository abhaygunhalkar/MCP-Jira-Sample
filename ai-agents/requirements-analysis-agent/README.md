# Requirements Analysis Agent

## Overview

The **Requirements Analysis Agent** is a domain‑agnostic, reasoning‑only AI agent whose sole responsibility is to read a functional requirements document and generate a structured Agile backlog in JSON format.

This agent **does not** create Jira tickets, invoke tools, or mutate any external systems.  
Its output is a deterministic JSON artifact that can be consumed by downstream agents or tools (e.g., Jira execution agents, validation agents, estimation agents).

---

## Agent Type

**Type:** Planning / Reasoning Agent  
**Scope:** Phase‑1 (Analysis only)  
**Autonomy Level:** Non‑autonomous (invoked explicitly)

This agent focuses exclusively on **understanding, interpreting, and structuring** requirements — not acting on them.

---

## What This Agent Does

✅ Reads a functional requirements document (e.g., `.docx`)  
✅ Uses an LLM (OpenAI) to reason about the content  
✅ Identifies **Epics** based on business capabilities  
✅ Breaks Epics into **User Stories**  
✅ Generates **Acceptance Criteria** for each story  
✅ Outputs a **structured JSON backlog**  
✅ Persists the output as a reusable artifact (`backlog.json`)  

---

## What This Agent Does *Not* Do

❌ Does not know about Jira  
❌ Does not create tickets  
❌ Does not use MCP or call tools  
❌ Does not make external system changes  
❌ Does not decide when to run  

These responsibilities are intentionally deferred to downstream agents.

---

## Why This Agent Is Independent

This agent is intentionally **not bound to Jira** or any execution platform.

Its output (`backlog.json`) can be reused by:
- Jira execution agents
- Azure DevOps agents
- Validation or quality‑checking agents
- Estimation or capacity‑planning agents
- Human review workflows

By keeping this agent independent, the system avoids premature coupling and supports scalable multi‑agent orchestration.

---

## High‑Level Flow

```text
Functional Requirements Document
        ↓
Text Extraction (Python)
        ↓
LLM Reasoning (OpenAI)
        ↓
Structured Backlog (JSON)
        ↓
Persisted Artifact (backlog.json)