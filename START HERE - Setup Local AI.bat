@echo off
title Local AI Studio - Setup
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\Setup-LocalAI.ps1"
if errorlevel 1 pause
