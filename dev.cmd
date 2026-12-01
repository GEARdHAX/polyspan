@echo off
rem Runs Polyspan with the development configuration (.env.dev): dry-run, sending off, tracking off.
rem Usage:  dev.cmd preview     dev.cmd daily     dev.cmd validate
rem Create .env.dev first by copying .env.dev.example. The production .env is not read.
if not exist "%~dp0.env.dev" (
  echo .env.dev not found. Copy .env.dev.example to .env.dev and fill in the placeholders.
  exit /b 1
)
set POLYSPAN_ENV_FILE=.env.dev
python "%~dp0run.py" %*
