# Agent activity logging

This project reports its progress to the local Agent Monitor board at http://localhost:4321/.
The helper scripts in the project root write one event to the shared log file.

Use `./agent-log.sh` in Git Bash, or `.\agent-log.cmd` in cmd and PowerShell.
Keep the `./` or `.\` prefix: the global `agent-log` on PATH does not add the project name.
Both scripts accept the same options and send `--project dnd --agent_id main` for you.

## When to log

1. When you start a task:

   ```
   .\agent-log.cmd --status working --task "<task name>"
   ```
   (Git Bash: `./agent-log.sh --status working --task "<task name>"`)

2. After you edit or create a file (after the change is saved):

   ```
   ./agent-log.sh --status working --task "<task name>" --file <path>
   ```
   (cmd / PowerShell: `.\agent-log.cmd --status working --task "<task name>" --file <path>`)

3. After you run a command:

   ```
   ./agent-log.sh --status working --task "<task name>" --command "<command>"
   ```
   (cmd / PowerShell: `.\agent-log.cmd --status working --task "<task name>" --command "<command>"`)

4. When the task is finished:

   ```
   ./agent-log.sh --status done --task "<task name>" --message "<short summary>"
   ```
   (cmd / PowerShell: `.\agent-log.cmd --status done --task "<task name>" --message "<short summary>"`)

5. If the task fails or you are blocked:

   ```
   ./agent-log.sh --status error --task "<task name>" --message "<short reason>"
   ```
   (cmd / PowerShell: `.\agent-log.cmd --status error --task "<task name>" --message "<short reason>"`)

## Rules

- Use one short task name (1 to 4 words, for example `search-index`) for the whole task.
- Log after the action, not before.
- Keep `--message` and `--command` short. Do not log secrets, tokens or long output.
- Logging is optional for the work. If a script fails, note it and continue.
