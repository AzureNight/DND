@echo off
rem Send one activity event to the Agent Monitor board (http://localhost:4321/).
rem Usage: run with a dot-backslash prefix, then options:
rem   --status working --task "search-index" --file tools/search_index.py
call "C:\Users\RaptorWrex\bin\agent-log.cmd" --project dnd --agent_id main %*
