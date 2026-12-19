@echo off
setlocal
cd /d "%~dp0"
set "BUN=%FREEBUFF_BUN%"
if not defined BUN if exist "%LOCALAPPDATA%\Programs\@codebufffreebuff-desktop\resources\bun\bun.exe" set "BUN=%LOCALAPPDATA%\Programs\@codebufffreebuff-desktop\resources\bun\bun.exe"
if not defined BUN set "BUN=bun"
start "Agent Dashboard Collector" /min "%BUN%" "%~dp0collect.mjs" --watch
start "" "%~dp0index.html"
endlocal