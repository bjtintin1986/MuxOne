#!/usr/bin/env bash
cd "$(dirname "$0")"
exec python3 muxone_server.py --port 8792
