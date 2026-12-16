#!/bin/sh
# Start the local map with its own data. Leave host instructions and hooks unchanged.
set -eu
cd "$(dirname "$0")"
umask 077
exec python3 -B serve.py --local-map --port "${AGENTFLEET_BRIDGE_PORT:-1701}"
