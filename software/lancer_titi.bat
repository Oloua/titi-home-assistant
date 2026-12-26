@echo off
cd /d "%~dp0"
set TITI_MODEL=qwen2.5:3b
set TITI_WHISPER=small
set TITI_VOICE=F4
set TITI_OLLAMA_URL=http://127.0.0.1:11434/api/chat
.venv\Scripts\python.exe titi_conv_test.py
pause
