#!/bin/bash

# LiveKit Vision Agent Setup Script
# This script helps you set up the LiveKit vision agent quickly

set -e  # Exit on error

echo "========================================"
echo "LiveKit Vision Agent Setup"
echo "========================================"
echo ""

# Check Python version
echo "Checking Python version..."
python_version=$(python3 --version 2>&1 | grep -oE '[0-9]+\.[0-9]+' | head -1)
echo "Found Python $python_version"

# Check if Python is 3.9+
required_version="3.9"
if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "Error: Python 3.9 or higher is required"
    exit 1
fi

# Ask user which installation method to use
echo ""
echo "Choose installation method:"
echo "1) pip (standard)"
echo "2) uv (faster, recommended)"
read -p "Enter choice [1-2]: " install_choice

# Install dependencies
echo ""
echo "Installing dependencies..."
if [ "$install_choice" = "2" ]; then
    # Check if uv is installed
    if ! command -v uv &> /dev/null; then
        echo "Installing uv..."
        curl -LsSf https://astral.sh/uv/install.sh | sh
        export PATH="$HOME/.cargo/bin:$PATH"
    fi
    uv pip install -r requirements.txt
else
    pip3 install -r requirements.txt
fi

echo ""
echo "Dependencies installed successfully!"

# Check if .env.local exists
if [ ! -f ".env.local" ]; then
    echo ""
    echo "No .env.local file found. Creating from template..."
    cp .env.example .env.local
    echo ""
    echo "⚠️  IMPORTANT: You need to edit .env.local and add your API keys!"
    echo ""
    echo "Required credentials:"
    echo "  1. LiveKit (get from https://cloud.livekit.io/)"
    echo "  2. OpenAI or Anthropic (for LLM)"
    echo "  3. Deepgram (for speech-to-text)"
    echo "  4. Cartesia (for text-to-speech)"
    echo ""
    read -p "Would you like to open .env.local in your default editor? [y/N]: " edit_env
    if [ "$edit_env" = "y" ] || [ "$edit_env" = "Y" ]; then
        ${EDITOR:-nano} .env.local
    fi
else
    echo ""
    echo "✓ .env.local file already exists"
fi

# Ask which agent to set up
echo ""
echo "Which agent would you like to set up?"
echo "1) vision_agent.py (OpenAI GPT-4o)"
echo "2) vision_agent_claude.py (Anthropic Claude)"
echo "3) vision_agent_enhanced.py (GPT-4o + YOLO detection)"
read -p "Enter choice [1-3]: " agent_choice

case $agent_choice in
    1)
        agent_file="vision_agent.py"
        ;;
    2)
        agent_file="vision_agent_claude.py"
        ;;
    3)
        agent_file="vision_agent_enhanced.py"
        # Check if YOLO model exists
        if [ ! -f "yolo11x-seg.pt" ]; then
            echo ""
            echo "YOLO model not found. It will be downloaded automatically on first run."
        fi
        ;;
    *)
        agent_file="vision_agent.py"
        ;;
esac

# Download model files
echo ""
echo "Downloading required model files..."
python3 "$agent_file" download-files

echo ""
echo "========================================"
echo "Setup Complete!"
echo "========================================"
echo ""
echo "To test your agent:"
echo ""
echo "  Development mode (creates test room):"
echo "    python3 $agent_file dev"
echo ""
echo "  Console mode (CLI testing):"
echo "    python3 $agent_file console"
echo ""
echo "  Production mode:"
echo "    python3 $agent_file start"
echo ""
echo "Documentation: See VISION_AGENT_README.md for more details"
echo ""
