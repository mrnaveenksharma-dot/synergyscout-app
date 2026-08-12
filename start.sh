#!/bin/bash
# One-click launcher for Synergy Scout
# Opens the app in your browser automatically. No setup needed.

cd "$(dirname "$0")/frontend" || exit 1

if [ ! -d node_modules ]; then
  echo "Installing frontend packages (first run only)…"
  npm install
fi

echo ""
echo "Starting Synergy Scout…"
echo "It will open in your browser shortly: http://localhost:3000"
echo "Press Ctrl+C to stop."
echo ""

open http://localhost:3000 2>/dev/null
npm run dev
