#!/bin/bash

# =============================================================
#  setup_jira_agent.sh
#  Location : <your-project>/Scripts/setup_jira_agent.sh
#  Purpose  : Bootstraps the jira-agent Python project
#  Usage    : bash ./Scripts/setup_jira_agent.sh
# =============================================================

set -e  # Exit immediately on any error

# ── Capture script location BEFORE any cd ────────────────────
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# ── Configurable ─────────────────────────────────────────────
PROJECT_NAME="jira-agent"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")/$PROJECT_NAME"
PYTHON=python3
# ─────────────────────────────────────────────────────────────

echo ""
echo "=================================================="
echo "  🚀  Jira Agent — Project Setup"
echo "=================================================="
echo ""

# 1. Create project root
echo "📁  Creating project folder at: $PROJECT_DIR"
mkdir -p "$PROJECT_DIR"

# 2. Create sub-folders
echo "📂  Creating folder structure..."
mkdir -p "$PROJECT_DIR/src" "$PROJECT_DIR/docs"

# 3. Create Python source files
echo "🐍  Creating Python source files..."
touch "$PROJECT_DIR/src/__init__.py"
touch "$PROJECT_DIR/src/agent.py"
touch "$PROJECT_DIR/src/mcp_client.py"
touch "$PROJECT_DIR/src/jira_tools.py"

# 4. Create .env template
echo "🔐  Creating .env template..."
cat > "$PROJECT_DIR/.env" << 'EOF'
# ── OpenAI ───────────────────────────────────────
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4o

# ── Jira ─────────────────────────────────────────
JIRA_BASE_URL=https://your-domain.atlassian.net
JIRA_EMAIL=your_email@example.com
JIRA_API_TOKEN=your_jira_api_token_here
JIRA_PROJECT_KEY=YOUR_PROJECT_KEY
EOF

# 5. Create .gitignore
echo "🚫  Creating .gitignore..."
cat > "$PROJECT_DIR/.gitignore" << 'EOF'
venv/
.env
__pycache__/
*.pyc
*.pyo
.DS_Store
EOF

# 6. Copy requirements.txt from Scripts folder (or create inline)
REQUIREMENTS_SRC="$SCRIPT_DIR/requirements.txt"

if [ -f "$REQUIREMENTS_SRC" ]; then
    echo "📦  Copying requirements.txt from Scripts folder..."
    cp "$REQUIREMENTS_SRC" "$PROJECT_DIR/requirements.txt"
else
    echo "📦  Creating requirements.txt..."
    cat > "$PROJECT_DIR/requirements.txt" << 'EOF'
# OpenAI SDK for agent & LLM calls
openai>=1.30.0

# Environment variable management
python-dotenv>=1.0.0

# MCP (Model Context Protocol) client
mcp>=1.0.0

# PDF reading support (for FDD documents)
pymupdf>=1.24.0

# HTTP requests (for Jira REST API fallback)
requests>=2.31.0
EOF
fi

# 7. Create virtual environment
echo "🌐  Creating Python virtual environment..."
$PYTHON -m venv "$PROJECT_DIR/venv"

# 8. Install dependencies (no source/activate needed — call pip directly)
echo "⬇️   Installing dependencies from requirements.txt..."
"$PROJECT_DIR/venv/bin/pip" install --upgrade pip --quiet
"$PROJECT_DIR/venv/bin/pip" install -r "$PROJECT_DIR/requirements.txt" --quiet

# 9. Print final structure
echo ""
echo "=================================================="
echo "  ✅  Setup Complete!"
echo "=================================================="
echo ""
echo "📂  Project structure:"
echo ""
find "$PROJECT_DIR" \
    -not -path "*/venv/*" \
    -not -path "*/__pycache__/*" \
    -not -path "*/.git/*" \
    | sed "s|$PROJECT_DIR||" \
    | sort
echo ""
echo "👉  Next steps:"
echo "    1. Place your FDD document inside:  $PROJECT_DIR/docs/"
echo "    2. Fill in your credentials in:     $PROJECT_DIR/.env"
echo "    3. Activate venv:                   source $PROJECT_DIR/venv/bin/activate"
echo ""