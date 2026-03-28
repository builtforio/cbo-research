#!/bin/bash
# CBO Research MCP Server — Setup Script (macOS)
# Run once: chmod +x setup.sh && ./setup.sh

set -e

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  CBO Research MCP Server — Setup"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# ── 1. Check Python ──────────────────────────────────────────────────────────
echo "Checking Python..."
if ! command -v python3 &>/dev/null; then
    echo "❌ Python 3 not found. Install via: brew install python3"
    exit 1
fi
PYTHON=$(command -v python3)
echo "✓ Python: $($PYTHON --version)"

# ── 2. Create venv ───────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"

echo ""
echo "Creating virtual environment..."
if [ ! -d "$VENV_DIR" ]; then
    $PYTHON -m venv "$VENV_DIR"
    echo "✓ Virtual environment created at $VENV_DIR"
else
    echo "✓ Virtual environment already exists"
fi

# ── 3. Install dependencies ──────────────────────────────────────────────────
echo ""
echo "Installing dependencies..."
"$VENV_DIR/bin/pip" install --quiet --upgrade pip
"$VENV_DIR/bin/pip" install --quiet -r "$SCRIPT_DIR/requirements.txt"
echo "✓ Dependencies installed (mcp)"

# ── 4. Make server executable ────────────────────────────────────────────────
chmod +x "$SCRIPT_DIR/server.py"

# ── 5. Build Claude config snippet ──────────────────────────────────────────
SERVER_PATH="$VENV_DIR/bin/python"
SCRIPT_PATH="$SCRIPT_DIR/server.py"

CONFIG_SNIPPET=$(cat <<EOF
{
  "mcpServers": {
    "cbo-research": {
      "command": "$SERVER_PATH",
      "args": ["$SCRIPT_PATH"]
    }
  }
}
EOF
)

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Setup complete!"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "Next step: add this to your Claude config."
echo ""
echo "For Claude Desktop, edit:"
echo "  ~/Library/Application Support/Claude/claude_desktop_config.json"
echo ""
echo "For Claude Code, run from this directory:"
echo "  claude mcp add cbo-research $SERVER_PATH $SCRIPT_PATH"
echo ""
echo "Or manually add this JSON block to your config:"
echo ""
echo "$CONFIG_SNIPPET"
echo ""
echo "After adding, restart Claude Desktop or start a new Claude Code session."
echo ""

# ── 6. Offer to add to Claude Code automatically ─────────────────────────────
if command -v claude &>/dev/null; then
    echo "Claude CLI detected. Add to Claude Code automatically? (y/n)"
    read -r response
    if [[ "$response" =~ ^[Yy]$ ]]; then
        claude mcp add cbo-research "$SERVER_PATH" "$SCRIPT_PATH"
        echo "✓ Added to Claude Code. Start a new session to use it."
    fi
fi
