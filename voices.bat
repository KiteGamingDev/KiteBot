@echo off
rem KiteBot by 2026 KiteGaming_Dev. All rights reserved.
cd /d "%~dp0"
py -m pip install piper-tts || goto fail
if not exist voices mkdir voices
py -m piper_tts.download_voices en_US-lessac-medium en_US-amy-medium en_US-ryan-medium en_GB-alan-medium --download-dir voices || goto fail
echo Done. Restart the bot, then pick a voice in /config.
goto end
:fail
echo Something went wrong. Take a screenshot of this window.
:end
pause
