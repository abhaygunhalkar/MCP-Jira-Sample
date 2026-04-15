import os
import json
from pathlib import Path
from docx import Document
from dotenv import load_dotenv
from openai import OpenAI

# --------------------------------------------------
# Path & Environment Setup
# --------------------------------------------------

# Resolve jira-agent root directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env from jira-agent/
load_dotenv(BASE_DIR / ".env")

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# --------------------------------------------------
# Part 1: Document Reader
# --------------------------------------------------

def read_requirements_doc(doc_path: str) -> str:
    """
    Reads a .docx functional requirements document and returns clean text.
    """
    document = Document(doc_path)
    paragraphs = [
        p.text.strip()
        for p in document.paragraphs
        if p.text and p.text.strip()
    ]
    return "\n".join(paragraphs)

# --------------------------------------------------
# Part 2: Prompt Builder
# --------------------------------------------------

def build_epic_story_prompt(requirements_text: str) -> str:
    return f"""
You are a senior Agile Product Manager and Business Analyst.

Your task:
1. Identify EPICS from the functional requirements
2. Break each epic into USER STORIES
3. Provide acceptance criteria for each story

Rules:
- Epics must represent business capabilities
- User stories must follow standard Agile format
- Do NOT include technical implementation details
- Do NOT mention Jira, tickets, or tools
- Output MUST be valid JSON only

Required JSON schema:
{{
  "epics": [
    {{
      "epic_name": "string",
      "epic_description": "string",
      "user_stories": [
        {{
          "story_title": "string",
          "story_description": "As a <user>, I want <capability> so that <value>",
          "acceptance_criteria": [
            "string"
          ]
        }}
      ]
    }}
  ]
}}

Functional Requirements:
------------------------
{requirements_text}
"""

# --------------------------------------------------
# Part 3: Epic & Story Extraction
# --------------------------------------------------

def extract_epics_and_stories(requirements_text: str) -> dict:
    prompt = build_epic_story_prompt(requirements_text)

    response = client.chat.completions.create(
        model="gpt-4o",
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": "You are precise, structured, and concise. You output ONLY valid JSON."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.2
    )

    raw_content = response.choices[0].message.content.strip()

    try:
        return json.loads(raw_content)
    except json.JSONDecodeError as e:
        print("\n❌ JSON PARSE FAILED")
        print("Raw model output:")
        print(raw_content)
        raise e

# --------------------------------------------------
# Part 4: Orchestration (Phase 1 Runner)
# --------------------------------------------------

def run_phase_1() -> dict:
    doc_path = BASE_DIR / "docs" / "jira-Functional_Requirement_Document.docx"
    output_path = BASE_DIR / "output" / "backlog.json"

    if not doc_path.exists():
        raise FileNotFoundError(f"Document not found: {doc_path}")

  
    # Step 1: Read document
    requirements_text = read_requirements_doc(str(doc_path))

    # Step 2: Use OpenAI to extract epics & stories
    epics_and_stories = extract_epics_and_stories(requirements_text)

    # Step 3: Persist Phase‑1 output
    save_backlog_to_file(epics_and_stories, output_path)


    return epics_and_stories

# --------------------------------------------------
# Save outout of epics and user stories to a JSON file
def save_backlog_to_file(backlog: dict, output_path: Path) -> None:
    """
    Saves the generated epics and user stories to a JSON file.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(backlog, f, indent=2)

    print(f"✅ Backlog saved to: {output_path}")

# --------------------------------------------------
# Entry Point
# --------------------------------------------------

if __name__ == "__main__":
    result = run_phase_1()
    print(json.dumps(result, indent=2))