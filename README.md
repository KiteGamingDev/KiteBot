# Server builder bot

1. At https://discord.com/developers/applications make a New Application. On the Bot page, copy the token.
2. OAuth2 > URL Generator: tick `bot` and `applications.commands`, then Administrator. Open the link and add the bot to an empty server.
3. Turn on Community in Server Settings first if you want real announcement channels.
4. Save the token in a file called `token.txt` in this folder. Never share it or upload it.
5. In a terminal in this folder:

       python3 -m venv venv
       ./venv/bin/pip install "discord.py>=2.7"
       ./venv/bin/python bot.py

6. In Discord type `/setup`, then give yourself the Owner role.

Edit presets/creator.json to change roles and channels. Copy it to make a new preset.

## Control panel
Stop bot.py, then run `./venv/bin/python app.py`. If tkinter is missing: `sudo apt install python3-tk`.
The bot is online while the window is open.

## Version 3
Needs `py -m pip install "discord.py[voice]>=2.7"`. Run `py app.py`.
Voice follow: in Discord turn on Settings > Advanced > Developer Mode, right-click yourself, Copy User ID.
Use /rolepanel in a channel to post the role menu. The bot's role must sit above the roles it gives.

## Sharing with a friend
They make their OWN bot and token at discord.com/developers, turn on Server Members Intent and
Message Content Intent, invite it, then double-click setup.bat. Never send anyone your token.txt.

---
Made by KiteGaming_Dev
- YouTube: https://www.youtube.com/@KiteGamingDev
- Discord: https://discord.gg/RqveH7qJ3M
