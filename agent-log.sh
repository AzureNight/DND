#!/bin/sh
# Send one activity event to the Agent Monitor board (http://localhost:4321/).
# Usage: ./agent-log.sh --status working --task "search-index" --file tools/search_index.py
exec "/c/Users/RaptorWrex/bin/agent-log" --project dnd --agent_id main "$@"
