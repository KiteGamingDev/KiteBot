@echo off
rem KiteBot by 2026 KiteGaming_Dev. All rights reserved.
cd /d "%~dp0"
py -m pip install "discord.py[voice]>=2.7" || goto fail
if exist token.txt goto run
set /p TOKEN=Paste your bot token and press Enter: 
>token.txt echo %TOKEN%
:run
py app.py
goto end
:fail
echo Install Python from python.org first, then run this again.
:end
pause
