#!/bin/bash
# Synergy Scout — double-click to launch
cd "$(dirname "$0")/frontend" || exit 1

if [ ! -d node_modules ]; then
  echo "Installing frontend packages (first run only)…"
  npm install
fi

echo ""
echo "Starting Synergy Scout…"
echo "Your browser will open at http://localhost:3000"
echo "When done, close this window or press Ctrl+C."
echo ""

sleep 1
open http://localhost:3000
npm run dev
