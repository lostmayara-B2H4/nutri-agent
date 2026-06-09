#!/bin/bash
set -e

echo "=== NutriAgent v2 starting ==="

# Install Python deps
pip install -q -r requirements.txt

# Build frontend (only if frontend/package.json present)
if [ -f "frontend/package.json" ]; then
  echo "Building frontend..."
  cd frontend
  npm install --silent
  npm run build
  cd ..
  echo "Frontend built to frontend/dist/"
fi

# Create data dirs
mkdir -p data/chroma data/lake

# Start FastAPI
echo "Starting NutriAgent API on :8000"
python main.py
