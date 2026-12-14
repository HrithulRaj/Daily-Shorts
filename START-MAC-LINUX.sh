#!/bin/bash
# AI Cowboy Studio: double-click (Mac: right-click > Open the first time) or run: bash START-MAC-LINUX.sh
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null; then
  echo "Python is not installed. Get it from https://www.python.org/downloads/ and run this again."; read -r; exit 1
fi
if ! command -v ffmpeg >/dev/null; then
  if command -v brew >/dev/null; then brew install ffmpeg
  elif command -v apt-get >/dev/null; then sudo apt-get install -y ffmpeg
  else echo "Please install ffmpeg (Mac: install Homebrew from https://brew.sh then run: brew install ffmpeg)"; read -r; exit 1; fi
fi
[ -x .venv/bin/python ] || { echo "First start: setting up, please wait 1-2 minutes..."; python3 -m venv .venv; }
.venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt
.venv/bin/python app.py
