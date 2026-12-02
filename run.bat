@echo off
title OmniTool PowerSuite
cd /d "%~dp0"
python omni.py
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo An error occurred launching OmniTool.
    pause
)
