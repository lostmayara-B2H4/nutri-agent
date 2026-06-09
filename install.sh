#!/bin/bash
set -e

echo "🚀 NutriAgent — Setup"
echo "━━━━━━━━━━━━━━━━━━━━"

# Python venv
if [ ! -d "venv" ]; then
  echo "📦 Creating virtual environment..."
  python3 -m venv venv
fi

source venv/bin/activate
echo "📥 Installing dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements.txt

# Data dirs
echo "📁 Creating data directories..."
mkdir -p data/chroma data/lake

# .env
if [ ! -f ".env" ]; then
  cp .env.example .env
  echo ""
  echo "⚠️  .env created from template."
  echo "   Edit .env before running NutriAgent."
else
  echo "✅ .env already exists."
fi

# Ollama model
echo ""
echo "🤖 Checking Ollama..."
if command -v ollama &> /dev/null; then
  MODEL=$(grep OLLAMA_MODEL .env | cut -d= -f2 | tr -d '"' || echo "qwen2.5:32b")
  FALLBACK="llama3.2:3b"
  if ! ollama list | grep -q "${MODEL%%:*}"; then
    echo "   Pulling fallback model $FALLBACK (faster)..."
    ollama pull "$FALLBACK"
    echo "   For best results, also run: ollama pull $MODEL"
  else
    echo "   ✅ Model $MODEL available."
  fi
else
  echo "   ⚠️  Ollama not found. Install from https://ollama.com"
  echo "      System will use OpenAI only (higher cost)."
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━"
echo "✅ NutriAgent installed!"
echo ""
echo "Next steps:"
echo "  1. Edit .env with your credentials"
echo "  2. source venv/bin/activate"
echo "  3. python -m nutri_agent"
echo ""
echo "Or run API only:  uvicorn api.main:app --reload"
echo "Or run bot only:  python -m bot.telegram_bot"
